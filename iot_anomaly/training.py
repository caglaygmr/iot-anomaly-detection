"""Isolation Forest modelinin eğitilmesi, kaydedilmesi ve yüklenmesi."""

import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import NUMERIC_FIELDS, WINDOW, build_features, feature_names
from .rules import range_reasons

MODEL_VERSION = 2  # özellik hesabı değişince artır
MIN_ROWS = 50


class ModelError(Exception):
    """Kullanıcıya gösterilebilecek model/eğitim hatası."""


def train_model(df: pd.DataFrame) -> dict:
    df = df.rename(columns=lambda c: c.strip().lower()).copy()
    if "timestamp" not in df.columns:
        raise ModelError("Eğitim verisinde 'timestamp' sütunu yok.")
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce", format="ISO8601")
    df = df.dropna(subset=["timestamp"])
    if "device" not in df.columns:
        df["device"] = "dev0"

    for c in NUMERIC_FIELDS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    num_cols = [c for c in NUMERIC_FIELDS if c in df.columns and df[c].notna().any()]
    if not num_cols:
        raise ModelError("Eğitim verisinde sayısal ölçüm bulunamadı.")

    # İmkânsız değerler hem eğitimden hem hareketli pencerelerden çıkarılır
    impossible = [
        bool(range_reasons({c: v for c, v in row.items() if pd.notna(v)}))
        for row in df[num_cols].to_dict("records")
    ]
    df = df[~np.array(impossible, dtype=bool)]
    if len(df) < MIN_ROWS:
        raise ModelError(f"Eğitim için en az {MIN_ROWS} geçerli satır gerekli, şu an {len(df)} var.")

    pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("iforest", IsolationForest(n_estimators=300, contamination=0.02, random_state=42, n_jobs=-1)),
    ])
    pipe.fit(build_features(df, num_cols))
    pipe.named_steps["iforest"].n_jobs = 1  # tek satırlık tahminde iş parçacığı açmak yavaşlatır
    return {
        "version": MODEL_VERSION,
        "model": pipe,
        "features": feature_names(num_cols),
        "num_cols": num_cols,
        "win": WINDOW,
        "rows": len(df),
        "devices": int(df["device"].nunique()),
    }


def train_from_csv(csv_path, model_path) -> dict:
    if not Path(csv_path).exists():
        raise ModelError("Eğitim verisi yok. Önce veri topla.")
    try:
        df = pd.read_csv(csv_path)
    except (pd.errors.EmptyDataError, pd.errors.ParserError) as e:
        raise ModelError(f"Eğitim verisi okunamadı: {e}") from e
    blob = train_model(df)
    tmp = Path(f"{model_path}.tmp")
    joblib.dump(blob, tmp)
    os.replace(tmp, model_path)
    return blob


def load_model(model_path) -> dict:
    if not Path(model_path).exists():
        raise ModelError("Model henüz eğitilmemiş.")
    try:
        blob = joblib.load(model_path)
    except Exception as e:
        raise ModelError("Model dosyası okunamadı, yeniden eğitilmeli.") from e
    if not isinstance(blob, dict) or blob.get("version") != MODEL_VERSION:
        raise ModelError("Model eski sürümle eğitilmiş, yeniden eğitilmeli.")
    return blob
