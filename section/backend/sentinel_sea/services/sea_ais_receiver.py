"""Sea's AIS receiver: keep the designated radio decoding, browser or not.

``sea.aisSdrRadioId`` names the radio the operator designated as the AIS receiver
(Settings › SEA). It is Sea's only source, so while one is designated it should be
decoding; otherwise none should. This
module makes that true from the backend: at startup and whenever the setting
changes — through Settings, a config upload or a hand-edited config file — it
asks the radio hub to start or stop
(``hub.decode.ais.{start,stop}``). It used to happen only when someone opened the
Sea page in a browser, so a headless or freshly installed Sentinel decoded
nothing until then (the plan's §6: sections keep ingesting headless).

The hub persists which radio is actually decoding (``sdr.ais_radio_id``); this
module only reads it, to know what to stop and whether the designated radio is
the one decoding.

A start can fail while the setting is right (the dongle is unplugged, or its
computer is off). The reason is kept for the map's notice (:func:`start_failure`),
and Sea's lifecycle tries again until the radio decodes.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

from backend.database import AsyncSessionLocal
from backend.platform.bus import bus
from backend.platform.settings_client import read_setting
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# The Sea setting whose change moves the receiver.
_TRIGGER_KEY = "aisSdrRadioId"

# Reconciles run in the background, one at a time; held so they aren't garbage-collected.
_background: set[asyncio.Task] = set()
_reconcile_lock = asyncio.Lock()

# How long to wait for the radio hub to start or stop a decode. Generous, since
# reaching a dongle can take seconds, but bounded: a request the hub never
# answers (it is down, or the broker refused the subject) must fail, so the
# reconcile lock is released and the caller's retry runs, instead of hanging.
HUB_REQUEST_TIMEOUT_S = 30.0


@dataclass(frozen=True)
class StartFailure:
    """Why the last start of a designated radio failed, worded for the operator."""

    radio_id: int
    message: str


# The hub's reply names hosts and socket errors; these say it in the operator's terms.
_FAILURE_MESSAGES = {
    "connect_failed": "The AIS SDR could not be reached",
    "unknown_radio": "The AIS SDR is no longer in the list of SDRs",
}
_GENERIC_FAILURE_MESSAGE = "The AIS SDR could not be started"

# The last failed start; None once a start succeeds or no receiver is wanted.
_last_start_failure: StartFailure | None = None


def _failure_message(reply: dict[str, Any]) -> str:
    """The operator's wording for a refused start. ``unavailable`` already carries its own."""
    if reply.get("reason") == "unavailable" and reply.get("message"):
        return str(reply["message"]).rstrip(".")
    return _FAILURE_MESSAGES.get(reply.get("reason", ""), _GENERIC_FAILURE_MESSAGE)


def _record_start_failure(radio_id: int, message: str) -> bool:
    """Keep the failure for the feed status; True when it differs from the last one (worth logging)."""
    global _last_start_failure
    failure = StartFailure(radio_id, message)
    is_new = failure != _last_start_failure
    _last_start_failure = failure
    return is_new


def _clear_start_failure() -> None:
    global _last_start_failure
    _last_start_failure = None


def start_failure(radio_id: int) -> str | None:
    """Why `radio_id` could not be started, or None when its last start worked or it was never tried."""
    if _last_start_failure is None or _last_start_failure.radio_id != radio_id:
        return None
    return _last_start_failure.message


async def desired_receiver(db: AsyncSession) -> int | None:
    """The radio that should be decoding AIS now: the designated one, or None."""
    designated = await read_setting(db, "sea", _TRIGGER_KEY, default=None)
    if not isinstance(designated, int) or isinstance(designated, bool):
        return None
    return designated


async def is_decoding(db: AsyncSession, radio_id: int, *, bridge_running: bool) -> bool:
    """Whether the running AIS bridge, if any, is on `radio_id` rather than an earlier receiver."""
    return bridge_running and await read_setting(db, "sdr", "ais_radio_id", default=None) == radio_id


async def needs_retry() -> bool:
    """Whether a receiver is designated but not decoding, so its start should be tried again."""
    try:
        async with AsyncSessionLocal() as db:
            wanted = await desired_receiver(db)
            if wanted is None:
                return False
            bridge_state = await bus.request("hub.decode.ais.status", {})
            return not await is_decoding(db, wanted, bridge_running=bool(bridge_state["running"]))
    except Exception:
        # Core or the hub did not answer, which is itself a reason to try again.
        logger.debug("Sea: could not check the AIS receiver", exc_info=True)
        return True


async def reconcile(db: AsyncSession) -> dict[str, Any] | None:
    """Ask the hub to make AIS decode match :func:`desired_receiver`.

    Returns the hub's reply, or None when nothing needed doing. Starting the
    radio that is already decoding is a no-op on the hub, so a start is always
    sent while a receiver is wanted — that is also what recovers a decode whose
    previous start failed (an unreachable dongle).
    """
    wanted = await desired_receiver(db)
    if wanted is not None:
        try:
            reply = await bus.request(
                "hub.decode.ais.start", {"radio_id": wanted, "db": db}, timeout=HUB_REQUEST_TIMEOUT_S
            )
        except Exception:
            _record_start_failure(wanted, _GENERIC_FAILURE_MESSAGE)
            raise
        if reply.get("ok"):
            _clear_start_failure()
        elif _record_start_failure(wanted, _failure_message(reply)):
            # Logged once per reason: this is retried every minute while the dongle is away.
            logger.warning("Sea: could not start AIS decode on radio %s: %s", wanted, reply.get("message"))
        return reply
    _clear_start_failure()
    decoding = await read_setting(db, "sdr", "ais_radio_id", default=None)
    if not isinstance(decoding, int) or isinstance(decoding, bool):
        return None
    return await bus.request("hub.decode.ais.stop", {"radio_id": decoding, "db": db}, timeout=HUB_REQUEST_TIMEOUT_S)


async def reconcile_now() -> bool:
    """Reconcile with a session of its own, never raising (startup and background use).

    Returns False when the reconcile itself failed (core's settings or the hub
    unreachable) — not when the hub answered that it couldn't start the radio.
    """
    async with _reconcile_lock:
        try:
            async with AsyncSessionLocal() as db:
                await reconcile(db)
        except Exception:
            logger.exception("Sea: AIS receiver reconcile failed")
            return False
    return True


async def _on_settings_changed(payload: dict) -> None:
    if _TRIGGER_KEY not in payload.get("keys", ()):
        return
    # In the background: reaching a dongle can take seconds, and a settings
    # save (whose PUT awaits its subscribers) must not wait for it.
    task = asyncio.create_task(reconcile_now(), name="sea-ais-receiver-reconcile")
    _background.add(task)
    task.add_done_callback(_background.discard)


# Registered at import time, like every other subscriber (tests skip lifespan).
bus.subscribe("settings.changed.sea", _on_settings_changed)
