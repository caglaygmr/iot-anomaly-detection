# fit_model.py (payload-compatible)
# Trains an IsolationForest model for telemetry with fields:
# battery (0-100), humidity (0-100), linkquality (0-255), temperature (°C), voltage (mV)
# Optional columns: timestamp, device/mac/id...
#
# Input CSV: train_newtopic.csv

import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
import joblib

CSV = "train_newtopic.csv"
MODEL_OUT = "model.pkl"
FEATURES_OUT = "features.txt"
WIN = 60  # rolling window length (rows) per device; tune to your sampling rate

df = pd.read_csv(CSV, parse_dates=["timestamp"], infer_datetime_format=True)
if df.empty:
    raise SystemExit("Training CSV is empty. Aborting.")

df.columns = [c.strip().lower() for c in df.columns]

# Numeric columns according to the user's payload
wanted = ["temperature","humidity","battery","linkquality","voltage"]
num_cols = [c for c in wanted if c in df.columns]
if not num_cols:
    raise SystemExit("No numeric telemetry columns found. Expected some of: " + ", ".join(wanted))

# Device id column detection
dev_col = None
for cand in ("device","mac","dev","sensor_id","id","blename","blename","name"):
    if cand in df.columns:
        dev_col = cand
        break
if dev_col is None:
    dev_col = "_device"
    df[dev_col] = "dev0"

# Timestamp
if "timestamp" not in df.columns:
    df["timestamp"] = pd.to_datetime("now")

df = df.sort_values(["timestamp", dev_col]).reset_index(drop=True)

def build_features(g: pd.DataFrame) -> pd.DataFrame:
    g = g.copy()
    g["msg_gap_s"] = g["timestamp"].diff().dt.total_seconds().fillna(0)

    for col in num_cols:
        g[f"d_{col}"] = g[col].diff()
        g[f"{col}_roll_mean"] = g[col].rolling(WIN, min_periods=1).mean()
        g[f"{col}_roll_std"]  = g[col].rolling(WIN, min_periods=1).std().fillna(0)
    return g

df_feat = df.groupby(dev_col, group_keys=False).apply(build_features)

# Hard-rule mask to avoid training on impossible data
def rule_flags(row):
    reasons = []
    if "temperature" in num_cols and (row["temperature"] < -20 or row["temperature"] > 80):
        reasons.append("bad_temp")
    if "humidity" in num_cols and (row["humidity"] < 0 or row["humidity"] > 100):
        reasons.append("bad_humidity")
    if "battery" in num_cols and (row["battery"] < 0 or row["battery"] > 100):
        reasons.append("bad_battery")
    if "linkquality" in num_cols and (row["linkquality"] < 0 or row["linkquality"] > 255):
        reasons.append("bad_linkquality")
    if "voltage" in num_cols and (row["voltage"] < 0 or row["voltage"] > 100000):
        reasons.append("bad_voltage")
    return len(reasons) > 0

train_df = df_feat[~df_feat.apply(rule_flags, axis=1)].copy()

features = []
features += num_cols
features += [f"d_{c}" for c in num_cols]
for c in num_cols:
    features += [f"{c}_roll_mean", f"{c}_roll_std"]
features += ["msg_gap_s"]

X = train_df[features].replace([np.inf, -np.inf], np.nan)

pipe = Pipeline([
    ("imputer", SimpleImputer(strategy="constant", fill_value=0.0)),
    ("scaler",  StandardScaler()),
    ("iforest", IsolationForest(
        n_estimators=300,
        contamination=0.02,
        random_state=42,
        n_jobs=-1
    ))
])

pipe.fit(X)

joblib.dump({"model": pipe, "features": features, "num_cols": num_cols, "win": WIN, "dev_col": dev_col}, MODEL_OUT)
with open(FEATURES_OUT, "w", encoding="utf-8") as f:
    for feat in features:
        f.write(feat + "\n")

print(f"[✅] Trained and saved to {MODEL_OUT}. Using numeric columns: {num_cols}")

