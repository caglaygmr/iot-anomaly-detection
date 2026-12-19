import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from fake_sensor import FakeSensor, sample_model
from iot_anomaly.detector import ANOMALY_FIELDS, Detector, ResultLogger
from iot_anomaly.features import FeatureState, build_features
from iot_anomaly.readings import Reading, parse_message
from iot_anomaly.settings import Settings, load_settings, save_settings
from iot_anomaly.storage import CsvLog
from iot_anomaly.training import ModelError, load_model, train_from_csv

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def model():
    return sample_model()


def reading(temp, dev="a", i=0):
    return Reading(T0 + timedelta(seconds=i), f"x/{dev}", dev, {"temperature": temp, "humidity": 45.0, "linkquality": 200.0})


def test_device_comes_from_topic():
    msg = json.dumps({"temperature": 20, "humidity": 40}).encode()
    assert parse_message("zigbee/ev/salon", msg).device == "salon"
    assert parse_message("zigbee/ev/depo", msg).device == "depo"


def test_device_in_payload_wins_and_nested_is_ignored():
    assert parse_message("a/b", b'{"temperature": 1, "device": "x"}').device == "x"
    assert parse_message("a/b", b'{"temperature": 1, "device": {"id": 1}}').device == "b"


@pytest.mark.parametrize("payload", [b"online", b"[1]", b"{}", b'{"battery": 5}', b'{"temperature": "abc"}', b'{"temperature": NaN}'])
def test_unusable_messages_are_skipped(payload):
    assert parse_message("a/b", payload) is None


def test_devices_do_not_share_history():
    det = Detector()
    for i in range(5):
        assert not det.process(reading(30, "sicak", i)).anomaly
        assert not det.process(reading(5, "soguk", i)).anomaly


def test_training_and_live_features_match():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({
        "timestamp": [T0 + timedelta(seconds=i) for i in range(200)],
        "device": ["a", "b"] * 100,
        "temperature": rng.normal(20, 2, 200),
    })
    df.loc[[10, 11, 50], "temperature"] = np.nan
    batch = build_features(df, ["temperature"])
    states = {d: FeatureState(["temperature"]) for d in "ab"}
    live = pd.DataFrame([states[r["device"]].update(r["timestamp"], r) for r in df.to_dict("records")])
    pd.testing.assert_frame_equal(batch, live[batch.columns])


def test_rules_without_model():
    det = Detector()
    det.process(reading(20))
    assert det.process(reading(95, i=1)).reasons == ["bad_temp_range", "abrupt_temp_change"]


def test_timeout_fires_once_until_data_returns():
    now = [0.0]
    det = Detector(timeout_s=10, clock=lambda: now[0])
    det.process(reading(20))
    now[0] = 11
    assert [r.reasons for r in det.check_timeouts()] == [["no_signal_timeout"]]
    assert det.check_timeouts() == []
    det.process(reading(20, i=1))
    now[0] = 30
    assert len(det.check_timeouts()) == 1


def test_old_log_is_archived_not_mixed(tmp_path):
    path = tmp_path / "anomalies_log.csv"
    path.write_text("timestamp,topic\n1,eski\n")
    logger = ResultLogger(path, tmp_path / "n.csv")
    logger.write(Detector().process(reading(95)))
    logger.write(Detector().process(reading(96)))
    assert logger.anomalies.archived.read_text() == "timestamp,topic\n1,eski\n"
    df = pd.read_csv(path)
    assert list(df.columns) == ANOMALY_FIELDS and len(df) == 2
    assert CsvLog(path, ANOMALY_FIELDS).archived is None


def test_settings_roundtrip(tmp_path, monkeypatch):
    for k in ("HOST", "PORT", "USERNAME", "PASSWORD", "TOPICS", "TLS"):
        monkeypatch.delenv(f"MQTT_{k}", raising=False)
    path = tmp_path / ".env"
    path.write_text("BASKA=1\nMQTT_HOST=eski\n")
    s = Settings("h", 1884, "u", "a'b\\c\\\\d${HOME}#\"! +x", ["a/#", "b"], True)
    save_settings(s, path)
    assert load_settings(path) == s
    assert "BASKA=1" in path.read_text() and path.stat().st_mode & 0o077 == 0
    assert s.password not in repr(s)


def test_train_save_load(tmp_path):
    src, csv, pkl = FakeSensor(seed=1, anomaly_rate=0), tmp_path / "t.csv", tmp_path / "m.pkl"
    with pytest.raises(ModelError):
        train_from_csv(csv, pkl)
    rows = [r.as_row() for i in range(60) for r in src.tick(T0 + timedelta(seconds=i))]
    pd.DataFrame(rows[:20]).to_csv(csv, index=False)
    with pytest.raises(ModelError):
        train_from_csv(csv, pkl)
    pd.DataFrame(rows).to_csv(csv, index=False)
    train_from_csv(csv, pkl)
    assert load_model(pkl)["num_cols"] == ["temperature", "humidity", "linkquality"]


def test_normal_is_quiet_and_injection_is_caught(model):
    src, det = FakeSensor(seed=3, anomaly_rate=0), Detector(model)
    results = [det.process(r) for i in range(300) for r in src.tick(T0 + timedelta(seconds=i))]
    assert sum(r.anomaly for r in results) / len(results) < 0.06
    src.inject("salon")
    hit = {r.device: det.process(r) for r in src.tick(T0 + timedelta(seconds=300))}
    assert "abrupt_temp_change" in hit["salon"].reasons  # modele değil kurala dayanır
