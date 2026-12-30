"""Sea section lifecycle: its own tables, the vessel store's upkeep and warm start, the AIS receiver."""

import asyncio
import contextlib

from backend.modules.manifest import section_manifest
from backend.platform.lifecycle import ModuleLifecycle

from sentinel_sea.database import create_sea_tables
from sentinel_sea.services import sea_ais_receiver
from sentinel_sea.services.vessel_upkeep import upkeep

# How often to check that the designated AIS radio is decoding, and try again if
# not. Its dongle may be unplugged, or its computer still starting, when Sea
# starts or the setting is saved; nothing else would retry it until the setting
# next changed.
RECEIVER_RETRY_S = 60

_receiver_task: asyncio.Task[None] | None = None


async def _keep_receiver_decoding() -> None:
    """Reconcile the receiver now, then again every `RECEIVER_RETRY_S` while it needs it."""
    reconciled = await sea_ais_receiver.reconcile_now()
    while True:
        await asyncio.sleep(RECEIVER_RETRY_S)
        # A failed reconcile may have left a radio to release, which needs_retry doesn't look for.
        if not reconciled or await sea_ais_receiver.needs_retry():
            reconciled = await sea_ais_receiver.reconcile_now()


async def _start() -> None:
    global _receiver_task
    # Warms the vessel store from the last snapshot, then expires and saves it on a tick.
    await upkeep.start()
    # With a designated AIS radio, start decoding now rather than when the Sea
    # page is first opened. In the background: it waits on the radio
    # hub, and Sea must finish starting whether or not the hub answers.
    _receiver_task = asyncio.create_task(_keep_receiver_decoding(), name="sea-ais-receiver-reconcile")


async def _stop() -> None:
    global _receiver_task
    if _receiver_task is not None:
        _receiver_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await _receiver_task
        _receiver_task = None
    await upkeep.stop()


# Core never creates Sea's tables; Sea does, in whatever database its process uses.
lifecycle = ModuleLifecycle(name="sea", prepare=create_sea_tables, start=_start, stop=_stop)

manifest = section_manifest("sea", display_name="SEA", nav_order=30, routes=["/api/sea/"])
