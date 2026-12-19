"""Terminal komutlarının ortak parçaları."""

import queue

from .mqtt_source import MqttSource
from .settings import load_settings


def stream(on_reading, on_idle=lambda: None):
    """Ctrl+C'ye kadar ölçümleri ana iş parçacığında işler."""
    settings = load_settings()
    if settings.problem():
        raise SystemExit(settings.problem() + " .env.example dosyasını .env olarak kopyalayıp doldur.")
    readings = queue.Queue()
    source = MqttSource(settings, readings.put, lambda state, text: print(f"[{state}] {text}"))
    source.start()
    print("Dinleniyor, durdurmak için Ctrl+C.")
    try:
        while True:
            try:
                on_reading(readings.get(timeout=1))
            except queue.Empty:
                pass
            on_idle()
    except KeyboardInterrupt:
        pass
    finally:
        source.stop()
