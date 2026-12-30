"""
services/sections/sea/backend/tests/test_routers_sea.py

The Sea HTTP surface:

    GET    /api/sea/vessels               — snapshot + feed status, bbox/max_rows validation
    GET    /api/sea/vessels/{mmsi}/track  — 400 / 404 / 200
    GET    /api/sea/status                — the AIS decode bridge's health
"""

import pytest
from backend.config import settings

from sentinel_sea.services import ais_store


@pytest.fixture(autouse=True)
def _fresh_store(monkeypatch):
    """Every test gets an empty store."""
    store = ais_store.AisVesselStore()
    monkeypatch.setattr(ais_store, "store", store)
    return store


def _ingest(store, mmsi="232012345", lat=51.07, lon=1.42, at=1_000_000):
    store.ingest_envelope(
        {
            "MessageType": "PositionReport",
            "MetaData": {
                "MMSI": mmsi,
                "ShipName": "PRIDE OF KENT",
                "latitude": lat,
                "longitude": lon,
                "time_utc": "2026-09-12T08:41:03Z",
            },
            "Message": {"PositionReport": {"Sog": 18.4, "Cog": 122.0}},
        },
        at,
    )


# ── /vessels ──────────────────────────────────────────────────────────────────


class TestVessels:
    def test_snapshot_carries_feed_status_and_cache_header(self, client, _fresh_store):
        _ingest(_fresh_store)
        response = client.get("/api/sea/vessels")
        assert response.status_code == 200
        assert response.headers["x-cache"] == "STALE"  # no receiver is decoding
        assert response.headers["cache-control"] == "no-store"
        body = response.json()
        assert [row["mmsi"] for row in body["vessels"]] == ["232012345"]
        assert body["status"] == "no-source" and body["vesselCount"] == 1

    def test_bbox_and_max_rows_limit_the_rows(self, client, _fresh_store):
        _ingest(_fresh_store, mmsi="232000001", lat=51, lon=1, at=1)
        _ingest(_fresh_store, mmsi="232000002", lat=52, lon=1, at=2)
        _ingest(_fresh_store, mmsi="232000003", lat=60, lon=1, at=3)
        body = client.get("/api/sea/vessels", params={"bbox": "50,0,53,2", "max_rows": 1}).json()
        assert [row["mmsi"] for row in body["vessels"]] == ["232000002"]
        assert client.get("/api/sea/vessels", params={"bbox": " "}).json()["vessels"] is not None

    @pytest.mark.parametrize("bbox", ["1,2,3", "a,b,c,d", "95,0,96,1", "10,0,5,1", "0,-181,1,0"])
    def test_malformed_bbox_is_400(self, client, bbox):
        assert client.get("/api/sea/vessels", params={"bbox": bbox}).status_code == 400

    @pytest.mark.parametrize("max_rows", [0, 50_001, "x"])
    def test_max_rows_out_of_range_is_422(self, client, max_rows):
        assert client.get("/api/sea/vessels", params={"max_rows": max_rows}).status_code == 422


# ── /vessels/{mmsi}/track ─────────────────────────────────────────────────────


class TestTrack:
    def test_track_of_known_vessel(self, client, _fresh_store):
        _ingest(_fresh_store)
        body = client.get("/api/sea/vessels/232012345/track").json()
        assert body["mmsi"] == "232012345" and body["vessel"]["name"] == "PRIDE OF KENT"
        assert body["samples"] == [{"lat": 51.07, "lon": 1.42, "t": 1789202463}]

    def test_unknown_vessel_is_404(self, client):
        assert client.get("/api/sea/vessels/232012345/track").status_code == 404

    @pytest.mark.parametrize("mmsi", ["abc", "1234", "12345678901", "232012345%27"])
    def test_invalid_mmsi_is_400(self, client, mmsi):
        assert client.get(f"/api/sea/vessels/{mmsi}/track").status_code == 400


# ── /status ───────────────────────────────────────────────────────────────────


class TestFeedStatus:
    """The feed is the SDR AIS decode bridge, whatever connectivity mode is stored."""

    @pytest.fixture(autouse=True)
    def _clear_ais_bridges(self):
        from sentinel_radio.services import sdr_decode

        sdr_decode._ais_bridges.clear()
        yield
        sdr_decode._ais_bridges.clear()

    def _register_bridge(self, *, running=True, on_channel=True, reachable=True):
        import asyncio

        from sentinel_radio.services import sdr_decode

        class _FakeBroadcaster:
            def subscribe_iq(self):
                return asyncio.Queue()

            def unsubscribe_iq(self, queue):
                pass

        bridge = sdr_decode.AisDecodeBridge(_FakeBroadcaster(), pcm_port=0)
        bridge._running = running
        bridge._on_channel = on_channel
        bridge._decoder_connected = reachable
        sdr_decode._ais_bridges["h1:1234"] = bridge
        return bridge

    def test_reports_no_source_without_a_receiver(self, client):
        # Nothing can ever arrive until a radio is designated — the one state
        # the operator can act on.
        body = client.get("/api/sea/status").json()
        assert body["status"] == "no-source"
        assert body["error"]

    @pytest.fixture()
    def designated_receiver(self, monkeypatch):
        """Radio 2 is chosen as the AIS SDR, and no start of it has failed yet."""
        from sentinel_sea.services import sea_ais_receiver

        settings_by_key = {("sea", "aisSdrRadioId"): 2}

        async def read_setting(_db, namespace, key, default=None):
            return settings_by_key.get((namespace, key), default)

        monkeypatch.setattr(sea_ais_receiver, "read_setting", read_setting)
        monkeypatch.setattr(sea_ais_receiver, "_last_start_failure", None)
        return settings_by_key

    @staticmethod
    def _fail_start(monkeypatch, radio_id=2):
        from sentinel_sea.services import sea_ais_receiver

        failure = sea_ais_receiver.StartFailure(radio_id, "The AIS SDR could not be reached")
        monkeypatch.setattr(sea_ais_receiver, "_last_start_failure", failure)

    def test_a_chosen_receiver_not_started_yet_is_connecting(self, client, designated_receiver):
        body = client.get("/api/sea/status").json()
        assert (body["status"], body["error"]) == ("connecting", None)

    def test_a_chosen_receiver_that_could_not_start_is_not_reported_as_missing(
        self, client, designated_receiver, monkeypatch
    ):
        self._fail_start(monkeypatch)
        response = client.get("/api/sea/vessels")
        assert response.json()["status"] == "receiver-down"
        assert response.json()["error"] == "The AIS SDR could not be reached"
        assert response.headers["X-Cache"] == "STALE"

    def test_reports_the_failure_while_an_earlier_receiver_still_decodes(
        self, client, designated_receiver, monkeypatch
    ):
        designated_receiver[("sdr", "ais_radio_id")] = 3
        self._register_bridge()
        self._fail_start(monkeypatch)
        assert client.get("/api/sea/status").json()["status"] == "receiver-down"

    def test_an_old_failure_is_ignored_once_the_receiver_decodes(self, client, designated_receiver, monkeypatch):
        # The page can start the decode itself, without the reconcile that clears the failure.
        designated_receiver[("sdr", "ais_radio_id")] = 2
        self._register_bridge()
        self._fail_start(monkeypatch)
        assert client.get("/api/sea/status").json()["status"] == "live"

    def test_reports_live_when_decoding_on_channel(self, client):
        self._register_bridge()
        body = client.get("/api/sea/status").json()
        assert body["status"] == "live"
        assert body["error"] is None
        assert body["onChannel"] is True
        assert body["decoderReachable"] is True
        assert body["channelAHz"] == settings.ais_channel_a_hz
        assert body["channelBHz"] == settings.ais_channel_b_hz

    def test_reports_down_when_the_sidecar_is_absent(self, client):
        # The bridge is serving PCM but no decoder has connected.
        self._register_bridge(reachable=False)
        body = client.get("/api/sea/status").json()
        assert body["status"] == "down"
        assert body["error"] == "The AIS decoder is not connected"

    def test_reports_stale_when_tuned_off_channel(self, client):
        # Deliberately NOT "live": the radio has been moved off 162 MHz, so
        # only silence reaches Direwolf and the picture is going stale.
        self._register_bridge(on_channel=False)
        body = client.get("/api/sea/status").json()
        assert body["status"] == "stale"

    def test_snapshot_carries_every_field_the_map_reads(self, client):
        # What the Sea store's SeaFeedInfo reads.
        self._register_bridge()
        body = client.get("/api/sea/vessels").json()
        for field in (
            "status",
            "error",
            "lastMessageAt",
            "silentForMs",
            "newestPositionAt",
            "vesselCount",
        ):
            assert field in body, field

    def test_serves_decoded_vessels_from_the_store(self, client, _fresh_store):
        self._register_bridge()
        _ingest(_fresh_store)
        body = client.get("/api/sea/vessels").json()
        assert [vessel["mmsi"] for vessel in body["vessels"]] == ["232012345"]
        assert body["vesselCount"] == 1

    def test_cache_header_is_stale_until_decode_is_live(self, client):
        assert client.get("/api/sea/vessels").headers["X-Cache"] == "STALE"
        self._register_bridge()
        assert client.get("/api/sea/vessels").headers["X-Cache"] == "LIVE"
