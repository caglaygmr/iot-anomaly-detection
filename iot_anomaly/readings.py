"""MQTT mesajlarını ölçüme çevirir."""

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from .features import NUMERIC_FIELDS, to_float

TRAIN_FIELDS = ["timestamp", "topic", "device", "temperature", "humidity", "linkquality"]


@dataclass
class Reading:
    ts: datetime
    topic: str
    device: str
    values: dict

    def as_row(self) -> dict:
        return {"timestamp": self.ts.isoformat(), "topic": self.topic, "device": self.device, **self.values}


def _timestamp(raw) -> datetime:
    if isinstance(raw, str):
        try:
            ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return (ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _device(topic: str, payload: dict) -> str:
    """Mesajda cihaz kimliği varsa onu, yoksa topic'in son parçasını kullanır."""
    for key in ("device", "mac", "sensor_id"):
        if isinstance(payload.get(key), (str, int)) and str(payload[key]).strip():
            return str(payload[key]).strip()
    parts = [p for p in topic.split("/") if p]
    return parts[-1] if parts else "bilinmeyen"


def parse_message(topic: str, payload: bytes):
    """Sıcaklık ya da nem içermeyen mesajlar için None döndürür."""
    try:
        data = json.loads(payload.decode("utf-8", errors="ignore"))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    values = {name: to_float(data.get(name)) for name in NUMERIC_FIELDS}
    if values["temperature"] is None and values["humidity"] is None:
        return None
    return Reading(_timestamp(data.get("timestamp")), topic, _device(topic, data), values)
