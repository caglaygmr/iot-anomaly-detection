"""Özellik hesabı. Eğitim ve canlı tespit aynı kodu kullanır, böylece değerler birebir aynı olur."""

import math
from collections import deque

import numpy as np
import pandas as pd

NUMERIC_FIELDS = ["temperature", "humidity", "battery", "linkquality", "voltage"]
WINDOW = 60  # cihaz başına hareketli pencere (mesaj sayısı)


def to_float(value):
    """Sonlu bir sayı ya da None döndürür."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def feature_names(num_cols) -> list:
    names = list(num_cols) + [f"d_{c}" for c in num_cols]
    for c in num_cols:
        names += [f"{c}_roll_mean", f"{c}_roll_std"]
    return names + ["msg_gap_s"]


class FeatureState:
    """Tek bir cihazın geçmişini tutar ve her mesaj için özellikleri üretir."""

    def __init__(self, num_cols, window=WINDOW):
        self.num_cols = list(num_cols)
        self.windows = {c: deque(maxlen=window) for c in self.num_cols}
        self.prev_ts = None

    def update(self, ts, values: dict) -> dict:
        gap = 0.0 if self.prev_ts is None else (ts - self.prev_ts).total_seconds()
        self.prev_ts = ts
        feats = {"msg_gap_s": max(gap, 0.0)}
        for c in self.num_cols:
            window = self.windows[c]
            value = to_float(values.get(c))
            feats[c] = np.nan if value is None else value
            feats[f"d_{c}"] = value - window[-1] if value is not None and window else 0.0
            if value is not None:
                window.append(value)
            feats[f"{c}_roll_mean"] = float(np.mean(window)) if window else np.nan
            feats[f"{c}_roll_std"] = float(np.std(window)) if window else np.nan
        return feats


def build_features(df: pd.DataFrame, num_cols, window=WINDOW) -> pd.DataFrame:
    """'timestamp' ve 'device' sütunlu tablo için, canlı tespitle aynı özellikleri üretir."""
    states, rows = {}, []
    ordered = df.sort_values("timestamp", kind="stable")
    for record in ordered.to_dict("records"):
        state = states.setdefault(record["device"], FeatureState(num_cols, window))
        rows.append(state.update(record["timestamp"], record))
    return pd.DataFrame(rows, columns=feature_names(num_cols), index=ordered.index)
