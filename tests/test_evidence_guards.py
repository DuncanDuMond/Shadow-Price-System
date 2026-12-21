from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from tdv_metals.config import (
    Anchor,
    ConfigError,
    ProviderConfig,
    ShadowModelConfig,
    settings_from_dict,
)
from tdv_metals.data import DataError, DataHub, DataRequest, DiskCache, normalize_ohlcv
from tdv_metals.service import ResearchService
from tdv_metals.shadow import attach_shadow_price


def local_settings(root):
    return settings_from_dict({
        "storage": {"sqlite_path": str(root / "state" / "test.sqlite3"),
                    "cache_dir": str(root / "cache")},
        "data": {"providers": {}, "instruments": [], "monetary_base_provider": None},
        "shadow_model": {"anchors": {}},
    })


def test_read_age_is_not_creation_age(tmp_path):
    service = ResearchService(local_settings(tmp_path))
    old = datetime.now(timezone.utc) - timedelta(days=7)
    original = {"timestamp": old.isoformat(), "data_age_days": 0}
    service.store.save_snapshot({"evidence": {"GOLD": original, "COPPER": {"timestamp": "bad"}}})
    row = service.signal_evidence("GOLD")
    assert 7 <= row["data_age_days"] < 7.1
    assert row["age_at_snapshot_creation"] == 0
    assert datetime.fromisoformat(row["read_at"]) >= old
    assert service.signal_evidence("COPPER")["data_age_days"] is None
    assert service.store.latest_snapshot()["evidence"]["GOLD"] == original


def test_bar_end_contract(tmp_path):
    path = tmp_path / "bars.csv"
    now = pd.Timestamp.now(tz="UTC")
    times = [now - pd.Timedelta(hours=2), now - pd.Timedelta(minutes=30), now + pd.Timedelta(hours=1)]
    pd.DataFrame({"timestamp": times, "close": [1, 2, 3]}).to_csv(path, index=False)
    cache = DiskCache(tmp_path / "cache", 10)
    request = DataRequest("GOLD")
    provider = ProviderConfig(kind="csv", path=str(path))
    with pytest.raises(DataError, match="bar_timestamp"):
        DataHub({"p": provider}, cache).fetch("p", request)
    for mode, expected in [("start", [1]), ("end", [1, 2])]:
        provider = ProviderConfig(kind="csv", path=str(path), bar_timestamp=mode, interval="1h")
        hub = DataHub({"p": provider}, cache)
        for _ in range(2):  # provider then cache
            bars = hub.fetch("p", request)
            assert bars["close"].tolist() == expected
            assert bars.iloc[0]["timestamp"] == times[0] + pd.Timedelta(hours=int(mode == "start"))


def test_monetary_base_age_release_and_vintage():
    model = ShadowModelConfig({"GOLD": (Anchor("a", "fixture", "2000-01-01", 1, 1,
                                                "https://example.org/test", True),)})
    prices = pd.DataFrame({"timestamp": pd.to_datetime(
        ["2024-01-02", "2024-01-05", "2024-01-08", "2024-06-01"], utc=True), "close": 1})
    series = normalize_ohlcv(pd.DataFrame({
        "timestamp": ["2024-01-01", "2024-01-01"], "close": [1, 2],
        "released_at": ["2024-01-04T00:00:00Z", "2024-01-04T00:00:00Z"],
        "vintage_at": ["2024-01-04T00:00:00Z", "2024-01-07T00:00:00Z"],
    }), role="series")
    frame = attach_shadow_price(prices, series, "GOLD", model)
    assert pd.isna(frame.loc[0, "shadow_price"])
    assert frame.loc[1:2, "shadow_price"].tolist() == [1, 2]
    assert frame.loc[1, "monetary_base_age_days"] == 4
    assert frame.loc[3, "monetary_base_status"] == "STALE"
    assert pd.isna(frame.loc[3, "shadow_price"])


def test_invalid_inputs_and_revision_order(tmp_path):
    for bad in (True, -1, 0, 0.5):
        with pytest.raises(ConfigError):
            ShadowModelConfig({}, max_base_age_days=bad)
    raw = pd.DataFrame({"timestamp": ["2024-01-01", "2024-01-02", "2024-01-01"],
                        "close": [1, 2, 3], "released_at": ["2024-01-02", "2024-01-03", "bad"]})
    with pytest.raises(DataError):
        normalize_ohlcv(raw, role="series")
    raw.loc[2, "released_at"] = "2024-01-04"
    cache = DiskCache(tmp_path, 10)
    cache.put("test", normalize_ohlcv(raw, role="series"))
    series = cache.get("test", role="series")
    assert len(series) == 3
    model = ShadowModelConfig({"GOLD": (Anchor("a", "fixture", "2000-01-01", 1, 1,
                                                "https://example.org/test", True),)})
    prices = pd.DataFrame({"timestamp": pd.to_datetime(["2024-01-04"], utc=True), "close": 1})
    assert attach_shadow_price(prices, series, "GOLD", model).loc[0, "monetary_base"] == 2
