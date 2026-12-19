from fake_sensor import FakeSensor

from iot_anomaly import learning, settings
from iot_anomaly.learning import Learner
from iot_anomaly.training import train_from_csv


def feed(learner, sensor, count):
    due = False
    for _ in range(count // 2):
        for reading in sensor.tick():
            due = learner.add(reading)
    return due


def test_learns_retrains_trims_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(learning, "FIRST_ROWS", 60)
    monkeypatch.setattr(learning, "MAX_ROWS", 120)
    learner, sensor = Learner(tmp_path), FakeSensor(seed=1, anomaly_rate=0)
    assert learner.model is None and not feed(learner, sensor, 58)
    assert Learner(tmp_path).rows == 58  # yarım kalan öğrenme sürer
    assert feed(learner, sensor, 2) and learner.progress == 100
    train_from_csv(learner.csv_path, learner.model_path)
    learner.trained()
    assert learner.model["rows"] == 60 and learner.next_train == 120
    assert feed(learner, sensor, 60)
    train_from_csv(learner.csv_path, learner.model_path)
    learner.trained()
    assert (learner.model["rows"], learner.rows, learner.next_train) == (120, 60, 120)
    again = Learner(tmp_path)
    assert again.model["rows"] == 120 and again.rows == 60 and again.next_train == 120


def test_failed_training_is_retried_later(tmp_path):
    learner = Learner(tmp_path)
    learner.rows = 200
    learner.failed()
    assert learner.next_train == 400


def test_each_connection_learns_separately(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path)
    s = settings.Settings
    a = settings.sensor_dir(s("h", 1883, "u", "p", ["a", "b"]))
    assert a == settings.sensor_dir(s("H", 1883, "u2", "p2", ["b", "a"]))
    assert a != settings.sensor_dir(s("h", 1883, "u", "p", ["c"]))
