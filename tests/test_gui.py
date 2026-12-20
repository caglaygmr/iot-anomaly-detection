import gc
import os
import time

import pytest
from fake_broker import FakeBroker
from fake_sensor import FakeSensor

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
gui = pytest.importorskip("iot_anomaly.gui")


def destroy(window):
    """Pencereyi ana iş parçacığında yok eder; yoksa çöp toplayıcı bunu başka bir iş parçacığında yapıp Qt'yi çökertebilir."""
    import shiboken6
    window.close()
    shiboken6.delete(window)
    gc.collect()


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setattr(gui.cfg, "DATA_DIR", tmp_path)
    for name in ("ENV_PATH", "ANOMALY_LOG", "NORMAL_LOG"):
        monkeypatch.setattr(gui.cfg, name, tmp_path / getattr(gui.cfg, name).name)
    for key in gui.cfg.KEYS:
        monkeypatch.delenv(key, raising=False)
    app = gui.create_app()
    w = gui.MainWindow()
    w.app = app
    yield w
    destroy(w)


def wait(window, condition, seconds=15):
    end = time.time() + seconds
    while not condition() and time.time() < end:
        window.app.processEvents()
        time.sleep(0.01)
    assert condition()


def fill(window, port, topics="ev/#"):
    page = window.connect_page
    page.host.setText("127.0.0.1")
    page.port.setValue(port)
    page.topics.setText(topics)


def messages(steps, seed=1):
    sensor = FakeSensor(seed=seed, anomaly_rate=0)
    return [(r.topic, {k: v for k, v in r.values.items() if v is not None})
            for _ in range(steps) for r in sensor.tick()]


def test_starts_on_connect_page_and_validates(window):
    page = window.connect_page
    assert window.pages.currentWidget() is page
    page.button.click()
    assert "Sunucu adresi" in page.message.text() and window.source is None


def test_first_use_learns_from_sensor_then_detects(window, tmp_path):
    data = messages(110) + [("ev/salon", {"temperature": 60.0, "humidity": 45.0, "linkquality": 200})]
    broker = FakeBroker(data)
    fill(window, broker.port)
    window.connect_page.button.click()
    wait(window, lambda: window.detector.model is not None and window.anomaly_count)
    assert window.pages.currentWidget() is window.monitor_page
    assert [window.device.itemText(i) for i in range(window.device.count())] == ["salon", "depo"]
    assert any("Sıcaklık aniden değişti" in window.table.item(i, 4).text() for i in range(window.table.rowCount()))
    assert "öğrendi" in window.learning_label.text() and gui.cfg.ANOMALY_LOG.exists()
    texts = " ".join(w.text() for kind in (gui.QPushButton, gui.QLabel, gui.QCheckBox) for w in window.findChildren(kind))
    assert "model" not in texts.lower() and "eğit" not in texts.lower()  # teknik terim gösterilmez
    old = window.session
    window.disconnect_btn.click()
    assert window.pages.currentWidget() is window.connect_page
    count = len(window.history["salon"])
    window.bridge.reading.emit(old, FakeSensor(seed=1).tick()[0])  # geç gelen mesaj yok sayılır
    assert len(window.history["salon"]) == count
    broker.close()


@pytest.mark.parametrize("case,expected", [("refused", "ulaşılamıyor"), ("bad_login", "reddetti")])
def test_failed_connection_keeps_form_editable(window, case, expected):
    broker = FakeBroker(return_code=5)
    if case == "refused":
        broker.close()
    fill(window, broker.port)
    window.connect_page.button.click()
    wait(window, lambda: window.source is None)
    page = window.connect_page
    assert expected in page.message.text()
    assert page.host.isEnabled() and window.pages.currentWidget() is page
    broker.close()


def test_saved_settings_are_prefilled(window):
    gui.cfg.save_settings(gui.cfg.Settings("h", 8883, "u", "p", ["a", "b"], True))
    again = gui.MainWindow()
    assert again.connect_page.value() == gui.cfg.load_settings()
    destroy(again)
