"""Sea's lifecycle, from the platform's test_modules_lifecycle.py before the sections got repos of their own."""

import asyncio

import pytest
from tests.in_process_app import IN_PROCESS_LIFECYCLES

from sentinel_sea import module as sea
from sentinel_sea.services.vessel_upkeep import upkeep


class TestSeaModule:
    async def test_stop_stops_the_vessel_upkeep(self, monkeypatch):
        stopped: list[str] = []

        async def upkeep_stop() -> None:
            stopped.append("upkeep")

        monkeypatch.setattr(upkeep, "stop", upkeep_stop)
        await sea.lifecycle.stop()

        assert stopped == ["upkeep"]

    async def test_start_starts_the_upkeep_then_reconciles_the_ais_receiver(self, monkeypatch):
        calls: list[str] = []

        async def upkeep_start() -> None:
            calls.append("upkeep")

        async def reconcile_now() -> bool:
            calls.append("receiver")
            return True

        monkeypatch.setattr(upkeep, "start", upkeep_start)
        monkeypatch.setattr(sea.sea_ais_receiver, "reconcile_now", reconcile_now)
        monkeypatch.setattr(sea, "_receiver_retry_task", None)
        await sea.lifecycle.start()
        # The reconcile runs in the background, after the upkeep has started.
        await asyncio.wait_for(sea._receiver_retry_task, timeout=1)
        assert calls == ["upkeep", "receiver"]

    def test_sea_starts_after_the_radio_hub(self):
        # The receiver asks the hub to decode, so the hub must be up first.
        order = [module.name for module in IN_PROCESS_LIFECYCLES]
        assert order.index("radio") < order.index("sea")


class TestSeaReceiverRetry:
    """A failed startup reconcile (core or the hub still starting) is retried
    every minute until it succeeds once (P6.4)."""

    @pytest.fixture(autouse=True)
    def quiet_upkeep(self, monkeypatch):
        async def upkeep_start() -> None:
            pass

        async def upkeep_stop() -> None:
            pass

        monkeypatch.setattr(upkeep, "start", upkeep_start)
        monkeypatch.setattr(upkeep, "stop", upkeep_stop)
        monkeypatch.setattr(sea, "_receiver_retry_task", None)

    def outcomes(self, monkeypatch, *results: bool) -> list[bool]:
        """Make reconcile_now return `results` in turn; returns the calls made."""
        remaining = iter(results)
        made: list[bool] = []

        async def reconcile_now() -> bool:
            result = next(remaining)
            made.append(result)
            return result

        monkeypatch.setattr(sea.sea_ais_receiver, "reconcile_now", reconcile_now)
        return made

    async def test_a_successful_startup_reconcile_needs_no_retry(self, monkeypatch):
        made = self.outcomes(monkeypatch, True)
        sleeps: list[float] = []

        async def record_sleep(seconds: float) -> None:
            sleeps.append(seconds)

        await sea.lifecycle.start()
        monkeypatch.setattr(sea.asyncio, "sleep", record_sleep)
        await asyncio.wait_for(sea._receiver_retry_task, timeout=1)

        assert made == [True]
        assert sleeps == []

    async def test_a_failed_start_schedules_a_retry(self, monkeypatch):
        self.outcomes(monkeypatch, False)

        await sea.lifecycle.start()
        try:
            assert sea._receiver_retry_task is not None
            assert not sea._receiver_retry_task.done()
        finally:
            await sea.lifecycle.stop()

    async def test_retries_a_minute_apart_until_one_succeeds(self, monkeypatch):
        made = self.outcomes(monkeypatch, False, False, True)
        sleeps: list[float] = []

        async def record_sleep(seconds: float) -> None:
            sleeps.append(seconds)

        monkeypatch.setattr(sea.asyncio, "sleep", record_sleep)

        await sea._reconcile_receiver_until_done()

        # The first try is immediate; each retry waits a minute.
        assert made == [False, False, True]
        assert sleeps == [sea.RECEIVER_RETRY_S] * 2
        assert sea.RECEIVER_RETRY_S == 60

    async def test_stop_cancels_a_pending_retry(self, monkeypatch):
        self.outcomes(monkeypatch, False)
        await sea.lifecycle.start()
        retry = sea._receiver_retry_task

        await sea.lifecycle.stop()

        assert retry is not None and retry.cancelled()
        assert sea._receiver_retry_task is None

    async def test_stop_still_stops_the_upkeep_after_a_retry(self, monkeypatch):
        self.outcomes(monkeypatch, False)
        stopped: list[str] = []

        async def upkeep_stop() -> None:
            stopped.append("upkeep")

        monkeypatch.setattr(upkeep, "stop", upkeep_stop)
        await sea.lifecycle.start()

        await sea.lifecycle.stop()

        assert stopped == ["upkeep"]


class TestReconcileNowReportsFailure:
    async def test_true_when_the_reconcile_ran(self, monkeypatch):
        async def reconcile(db) -> None:
            return None

        monkeypatch.setattr(sea.sea_ais_receiver, "reconcile", reconcile)

        assert await sea.sea_ais_receiver.reconcile_now() is True

    async def test_false_and_logged_when_it_raised(self, monkeypatch, caplog):
        async def reconcile(db) -> None:
            raise LookupError("no responder for hub.decode.ais.start")

        monkeypatch.setattr(sea.sea_ais_receiver, "reconcile", reconcile)

        assert await sea.sea_ais_receiver.reconcile_now() is False
        assert "AIS receiver reconcile failed" in caplog.text
