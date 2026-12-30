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
        monkeypatch.setattr(sea, "_receiver_task", None)
        await sea.lifecycle.start()
        # The reconcile runs in the background, after the upkeep has started.
        await asyncio.sleep(0)
        await sea.lifecycle.stop()
        assert calls == ["upkeep", "receiver"]

    def test_sea_starts_after_the_radio_hub(self):
        # The receiver asks the hub to decode, so the hub must be up first.
        order = [module.name for module in IN_PROCESS_LIFECYCLES]
        assert order.index("radio") < order.index("sea")


class TestSeaReceiverRetry:
    """A designated radio that isn't decoding is tried again every minute."""

    @pytest.fixture(autouse=True)
    def quiet_upkeep(self, monkeypatch):
        async def upkeep_start() -> None:
            pass

        async def upkeep_stop() -> None:
            pass

        monkeypatch.setattr(upkeep, "start", upkeep_start)
        monkeypatch.setattr(upkeep, "stop", upkeep_stop)
        monkeypatch.setattr(sea, "_receiver_task", None)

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

    async def test_a_failed_start_schedules_a_retry(self, monkeypatch):
        self.outcomes(monkeypatch, False)

        await sea.lifecycle.start()
        try:
            assert sea._receiver_task is not None
            assert not sea._receiver_task.done()
        finally:
            await sea.lifecycle.stop()

    async def run_checks(self, monkeypatch, needs_retry: list[bool]) -> tuple[list[float], list[bool]]:
        """Run the loop until `needs_retry` answers run out; returns the waits and the answers used."""
        remaining = iter(needs_retry)
        waits: list[float] = []
        asked: list[bool] = []

        class NoMoreChecks(Exception):
            """Ends the loop, which otherwise runs for as long as Sea does."""

        async def record_sleep(seconds: float) -> None:
            waits.append(seconds)

        async def next_answer() -> bool:
            for answer in remaining:
                asked.append(answer)
                return answer
            raise NoMoreChecks

        monkeypatch.setattr(sea.asyncio, "sleep", record_sleep)
        monkeypatch.setattr(sea.sea_ais_receiver, "needs_retry", next_answer)
        with pytest.raises(NoMoreChecks):
            await sea._keep_receiver_decoding()
        return waits, asked

    async def test_tries_again_each_minute_only_while_it_is_not_decoding(self, monkeypatch):
        made = self.outcomes(monkeypatch, True, True)
        waits, asked = await self.run_checks(monkeypatch, [False, True, False])
        assert made == [True, True]  # at startup, then for the one check that needed it
        assert asked == [False, True, False]
        assert waits == [60] * 4

    async def test_a_reconcile_that_failed_is_repeated_without_asking(self, monkeypatch):
        made = self.outcomes(monkeypatch, False, False, True)
        waits, asked = await self.run_checks(monkeypatch, [False])
        assert made == [False, False, True]
        assert asked == [False]
        assert waits == [60] * 4

    async def test_stop_cancels_a_pending_retry(self, monkeypatch):
        self.outcomes(monkeypatch, False)
        await sea.lifecycle.start()
        retry = sea._receiver_task

        await sea.lifecycle.stop()

        assert retry is not None and retry.cancelled()
        assert sea._receiver_task is None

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
