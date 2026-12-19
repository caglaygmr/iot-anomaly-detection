"""Testler için yapay sensör verisi. Uygulamada kullanılmaz."""

import math
import random
from datetime import datetime, timedelta, timezone

import pandas as pd

from iot_anomaly.readings import Reading
from iot_anomaly.training import train_model

DEVICES = {"salon": (24.0, 45.0), "depo": (18.0, 58.0)}


def _values(rng, base, step):
    temp, hum = base
    wave = math.sin(step / 40)
    return {
        "temperature": round(temp + 0.8 * wave + rng.gauss(0, 0.08), 2),
        "humidity": round(hum - 2.0 * wave + rng.gauss(0, 0.25), 2),
        "battery": None,
        "linkquality": float(min(255, max(0, round(rng.gauss(200, 8))))),
        "voltage": None,
    }


def sample_model() -> dict:
    """Normal yapay veriyle, diske yazmadan küçük bir model eğitir."""
    rng = random.Random(7)
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    rows = []
    for session in range(10):
        for name, base in DEVICES.items():
            offset = rng.randrange(250)
            for i in range(120):
                ts = start + timedelta(hours=session, seconds=i + rng.uniform(-0.05, 0.05))
                rows.append({"timestamp": ts.isoformat(), "device": f"{name}-{session}",
                             **_values(rng, base, offset + i)})
    return train_model(pd.DataFrame(rows))


class FakeSensor:
    """Her tick() çağrısında cihaz başına bir ölçüm üretir."""

    def __init__(self, seed=None, anomaly_rate=0.01):
        self.rng = random.Random(seed)
        self.anomaly_rate = anomaly_rate
        self.step = 0
        self.pending = set()

    def inject(self, device):
        self.pending.add(device)

    def tick(self, now=None) -> list:
        now = now or datetime.now(timezone.utc)
        self.step += 1
        readings = []
        for name, base in DEVICES.items():
            values = _values(self.rng, base, self.step)
            if name in self.pending or self.rng.random() < self.anomaly_rate:
                self.pending.discard(name)
                values["temperature"] = round(values["temperature"] + self.rng.choice([-1, 1]) * self.rng.uniform(8, 14), 2)
            readings.append(Reading(now, f"ev/{name}", name, values))
        return readings
