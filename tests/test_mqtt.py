"""Gerçek paho istemcisini yerel sahte sunucuya karşı dener."""

import queue

from fake_broker import FakeBroker

from iot_anomaly.mqtt_source import MqttSource
from iot_anomaly.settings import Settings


def connect(broker):
    readings, statuses = queue.Queue(), queue.Queue()
    source = MqttSource(Settings("127.0.0.1", broker.port, "kullanici", "gizli", ["ev/#"]),
                        readings.put, lambda *s: statuses.put(s))
    source.start()
    return source, readings, statuses


def test_connect_subscribe_and_receive():
    broker = FakeBroker([("ev/oda1", {"temperature": 21.5})])
    source, readings, statuses = connect(broker)
    try:
        assert statuses.get(timeout=5)[0] == "connected"
        reading = readings.get(timeout=5)
        assert (reading.device, reading.values["temperature"]) == ("oda1", 21.5)
        assert b"kullanici" in broker.seen[0] and b"gizli" in broker.seen[0] and b"ev/#" in broker.seen[1]
    finally:
        source.stop()
        broker.close()


def test_rejected_login_is_reported():
    broker = FakeBroker(return_code=5)
    source, _, statuses = connect(broker)
    try:
        assert statuses.get(timeout=5)[0] == "error"
    finally:
        source.stop()
        broker.close()
