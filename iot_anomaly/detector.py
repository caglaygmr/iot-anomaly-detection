"""Model ve kuralları birleştiren canlı tespit."""

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd

from .features import NUMERIC_FIELDS, WINDOW, FeatureState, feature_names
from .rules import TEMP_JUMP_LIMIT, TIMEOUT_S, range_reasons
from .storage import CsvLog

ANOMALY_FIELDS = ["timestamp", "device", "reason", "score"] + feature_names(NUMERIC_FIELDS)
NORMAL_FIELDS = ["timestamp", "device", "score"]


@dataclass
class Result:
    ts: datetime
    device: str
    values: dict
    score: float = None  # model yoksa None; negatif değer anomali
    reasons: list = field(default_factory=list)
    features: dict = field(default_factory=dict)

    @property
    def anomaly(self) -> bool:
        return bool(self.reasons)


class Detector:
    """model None ise yalnızca kurallar çalışır."""

    def __init__(self, model=None, timeout_s=TIMEOUT_S, clock=time.monotonic):
        self.model = model
        self.timeout_s = timeout_s
        self.clock = clock
        self.states = {}
        self.last_seen = {}
        self.timed_out = set()

    def process(self, reading) -> Result:
        dev = reading.device
        if dev not in self.states:
            self.states[dev] = FeatureState(NUMERIC_FIELDS, self.model["win"] if self.model else WINDOW)
        feats = self.states[dev].update(reading.ts, reading.values)
        self.last_seen[dev] = self.clock()
        self.timed_out.discard(dev)

        reasons = range_reasons(reading.values)
        if abs(feats["d_temperature"]) > TEMP_JUMP_LIMIT:
            reasons.append("abrupt_temp_change")
        score = None
        if self.model:
            X = pd.DataFrame([feats])[self.model["features"]]
            score = float(self.model["model"].decision_function(X)[0])
            if score < 0:
                reasons.insert(0, "model")
        return Result(reading.ts, dev, reading.values, score, reasons, feats)

    def check_timeouts(self) -> list:
        """Susan her cihaz için, yeniden veri gelene kadar bir kez uyarı üretir."""
        now, results = self.clock(), []
        for dev, seen in self.last_seen.items():
            if now - seen > self.timeout_s and dev not in self.timed_out:
                self.timed_out.add(dev)
                results.append(Result(
                    datetime.now(timezone.utc), dev, {},
                    reasons=["no_signal_timeout"], features={"msg_gap_s": now - seen},
                ))
        return results


class ResultLogger:
    def __init__(self, anomaly_path, normal_path):
        self.anomalies = CsvLog(anomaly_path, ANOMALY_FIELDS)
        self.normals = CsvLog(normal_path, NORMAL_FIELDS)

    def write(self, result: Result):
        log = self.anomalies if result.anomaly else self.normals
        log.append({
            **result.features,
            "timestamp": result.ts.isoformat(),
            "device": result.device,
            "reason": "+".join(result.reasons),
            "score": result.score,
        })
