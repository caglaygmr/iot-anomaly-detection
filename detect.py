# detect.py
# Real-time anomaly detection (Rules + IsolationForest) for MQTT messages
# Expected payload JSON keys: temperature, humidity, battery, rssi, timestamp[, device/mac/...]
# Writes anomalies to anomalies_log.csv

import json
import time
import math
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import paho.mqtt.client as mqtt

from config import BROKER_HOST, BROKER_PORT, PASSWORD, TOPICS, USERNAME

# --- CONFIG ---
MODEL_PATH  = "model.pkl"
ANOMALY_LOG = "anomalies_log.csv"
NORMAL_LOG  = "normals_log.csv"

# Rules / thresholds
TIMEOUT_S   = 300     # no message => anomaly via watchdog
DT_LIMIT    = 6.0     # sudden |ΔT| in °C
LQI_MIN, LQI_MAX = 0, 255
BAT_MIN, BAT_MAX = 0, 100
HUM_MIN, HUM_MAX = 0, 100
TEMP_MIN, TEMP_MAX = -20, 80
VOLT_MIN, VOLT_MAX = 0, 100000  # mV

# --- STATE ---
class DevState:
    def __init__(self, num_cols, win):
        self.win = win
        self.num_cols = num_cols
        self.q = {c: deque(maxlen=win) for c in num_cols}
        self.prev = {c: None for c in num_cols}
        self.prev_ts = None

    def update(self, ts: datetime, row: dict):
        feats = {}
        # gap
        if self.prev_ts is None:
            msg_gap_s = 0.0
        else:
            msg_gap_s = (ts - self.prev_ts).total_seconds()
        feats["msg_gap_s"] = float(max(msg_gap_s, 0.0))
        self.prev_ts = ts

        for c in self.num_cols:
            val = row.get(c)
            val = float(val) if (val is not None and not (isinstance(val, float) and math.isnan(val))) else np.nan
            prev_val = self.prev[c]
            feats[f"d_{c}"] = float(val - prev_val) if (prev_val is not None and not math.isnan(val) and not math.isnan(prev_val)) else 0.0
            self.prev[c] = val
            self.q[c].append(val if not (isinstance(val, float) and math.isnan(val)) else 0.0)
            arr = np.array(self.q[c], dtype=float)
            feats[f"{c}_roll_mean"] = float(np.mean(arr)) if arr.size else 0.0
            feats[f"{c}_roll_std"]  = float(np.std(arr)) if arr.size else 0.0
        return feats

pipe_blob = joblib.load(MODEL_PATH)
pipe      = pipe_blob["model"]
FEATURES  = pipe_blob["features"]
NUM_COLS  = pipe_blob["num_cols"]
STATE_WIN = pipe_blob["win"]
DEV_COL   = pipe_blob["dev_col"]

state = {}
last_seen = defaultdict(lambda: 0.0)

def ensure_csv(path, fieldnames):
    if not Path(path).exists():
        pd.DataFrame(columns=fieldnames).to_csv(path, index=False, mode="w")

ANOMALY_FIELDS = ["timestamp","device","reason","score"] + NUM_COLS + [f"d_{c}" for c in NUM_COLS] + \
                 [f"{c}_roll_mean" for c in NUM_COLS] + [f"{c}_roll_std" for c in NUM_COLS] + ["msg_gap_s"]
NORMAL_FIELDS  = ["timestamp","device","score"]
ensure_csv(ANOMALY_LOG, ANOMALY_FIELDS)
ensure_csv(NORMAL_LOG, NORMAL_FIELDS)

def parse_json(payload: str):
    try:
        obj = json.loads(payload)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}

def hard_rule_reasons(row: dict, feat: dict) -> list:
    reasons = []
    t = row.get("temperature")
    h = row.get("humidity")
    b = row.get("battery")
    lqi = row.get("linkquality")
    v = row.get("voltage")

    if t is not None and (t < TEMP_MIN or t > TEMP_MAX):
        reasons.append("bad_temp_range")
    if h is not None and (h < HUM_MIN or h > HUM_MAX):
        reasons.append("bad_humidity_range")
    if b is not None and (b < BAT_MIN or b > BAT_MAX):
        reasons.append("bad_battery_range")
    if lqi is not None and (lqi < LQI_MIN or lqi > LQI_MAX):
        reasons.append("bad_linkquality_range")
    if v is not None and (v < VOLT_MIN or v > VOLT_MAX):
        reasons.append("bad_voltage_range")

    dT = feat.get("d_temperature")
    if dT is not None and abs(dT) > DT_LIMIT:
        reasons.append("abrupt_temp_change")

    return reasons

def on_connect(client, userdata, flags, rc, properties):
    if rc == 0:
        print("[✅] Connected")
        for t in TOPICS:
            client.subscribe(t)
            print(f"[🔔] Subscribed: {t}")
    else:
        print(f"[❌] Connect failed: {rc}")

def on_message(client, userdata, message):
    try:
        payload = message.payload.decode("utf-8", errors="ignore")
        obj = parse_json(payload)

        # timestamp
        ts_str = obj.get("timestamp") or datetime.now(timezone.utc).isoformat()
        try:
            ts = datetime.fromisoformat(ts_str.replace("Z","+00:00"))
        except Exception:
            ts = datetime.now(timezone.utc)

        # device
        dev = None
        for k in ("device","mac","sensor_id","id","name"):
            if k in obj:
                dev = str(obj[k])
                break
        if dev is None:
            dev = "dev0"

        # numeric row (only those used in training)
        row = {c: obj.get(c) for c in NUM_COLS}

        # init state
        if dev not in state:
            state[dev] = DevState(NUM_COLS, STATE_WIN)

        feats = state[dev].update(ts, row)

        # build full feature vector expected by model
        feat_row = {**row}
        for c in NUM_COLS:
            feat_row[f"d_{c}"] = feats.get(f"d_{c}", 0.0)
            feat_row[f"{c}_roll_mean"] = feats.get(f"{c}_roll_mean", 0.0)
            feat_row[f"{c}_roll_std"]  = feats.get(f"{c}_roll_std", 0.0)
        feat_row["msg_gap_s"] = feats.get("msg_gap_s", 0.0)

        # rules
        reasons = hard_rule_reasons(row, feat_row)

        # model prediction
        X = pd.DataFrame([[feat_row.get(f, 0.0) for f in FEATURES]], columns=FEATURES)
        # go through pipeline correctly
        X_imp = pipe.named_steps["imputer"].transform(X)
        X_scl = pipe.named_steps["scaler"].transform(X_imp)
        score = float(pipe.named_steps["iforest"].decision_function(X_scl)[0])
        pred  = int(pipe.predict(X)[0])  # -1 anomaly, 1 normal

        anomaly = (pred == -1) or (len(reasons) > 0)
        if pred == -1 and reasons:
            reason_str = "model+" + "+".join(reasons)
        elif pred == -1:
            reason_str = "model"
        else:
            reason_str = "+".join(reasons)

        ts_out = ts.isoformat()
        if anomaly:
            row_out = {"timestamp": ts_out, "device": dev, "reason": reason_str or "rule", "score": score}
            for c in NUM_COLS:
                row_out[c] = row.get(c, np.nan)
                row_out[f"d_{c}"] = feat_row.get(f"d_{c}", 0.0)
                row_out[f"{c}_roll_mean"] = feat_row.get(f"{c}_roll_mean", 0.0)
                row_out[f"{c}_roll_std"]  = feat_row.get(f"{c}_roll_std", 0.0)
            row_out["msg_gap_s"] = feat_row["msg_gap_s"]
            pd.DataFrame([row_out]).to_csv(ANOMALY_LOG, index=False, mode="a", header=False)
            print(f"[🚨] {ts_out} dev={dev} reason={reason_str} score={score:.4f}")
        else:
            pd.DataFrame([{"timestamp": ts_out, "device": dev, "score": score}]).to_csv(NORMAL_LOG, index=False, mode="a", header=False)
            print(f"[OK] {ts_out} dev={dev} score={score:.4f}")

        last_seen[dev] = time.time()
    except Exception as e:
        print(f"[ERR] on_message: {e}")

def watchdog_loop():
    while True:
        now = time.time()
        for dev, last in list(last_seen.items()):
            if last == 0:
                continue
            gap = now - last
            if gap > TIMEOUT_S:
                ts_out = datetime.now(timezone.utc).isoformat()
                row_out = {
                    "timestamp": ts_out,
                    "device": dev,
                    "reason": "no_signal_timeout",
                    "score": np.nan,
                    "msg_gap_s": gap
                }
                for c in NUM_COLS:
                    row_out.setdefault(c, np.nan)
                    row_out.setdefault(f"d_{c}", 0.0)
                    row_out.setdefault(f"{c}_roll_mean", 0.0)
                    row_out.setdefault(f"{c}_roll_std", 0.0)
                pd.DataFrame([row_out]).to_csv(ANOMALY_LOG, index=False, mode="a", header=False)
                print(f"[⏱️🚨] {ts_out} dev={dev} reason=no_signal_timeout gap={gap:.1f}s")
                last_seen[dev] = now
        time.sleep(5)

def main():
    import threading
    t = threading.Thread(target=watchdog_loop, daemon=True)
    t.start()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if USERNAME and PASSWORD:
        client.username_pw_set(USERNAME, PASSWORD)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
    client.loop_forever()

if __name__ == "__main__":
    main()
