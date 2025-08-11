# ornek_cikarma_mqtt.py
# Amaç: Yeni server/topic’ten gelen termometre verilerini CSV’ye örnek (training) olarak kaydetmek.
# Not: Topic/broker bilgilerini aşağıda kolayca değiştirebilirsin.

import csv
import json
import os
from datetime import datetime, timezone
from typing import Optional

import paho.mqtt.client as mqtt

# --- K O N F I G ---
BROKER_HOST = "localhost"     # <- yeni server IP/host
BROKER_PORT = 1883           # <- port
USERNAME    = "kullanici"    # örn: "cagla"  (yoksa None bırak)
PASSWORD    =  "REDACTED"      # örn: "sifre"  (yoksa None bırak)

# İstediğin kadar topic ekleyebilirsin; scripti açıp burayı değiştireceksin demiştin:
TOPICS = [
    "zigbee2mqtt/cihaz/cihaz/#",        # <- yeni topic(ler)
]

OUT_CSV   = "train_newtopic.csv"
HEADERS   = ["timestamp", "topic", "device", "temperature", "humidity", "linkquality"]

# Sadece ekran çıktısı kontrolü
PRINT_EVERY = 20  # her 20 kayıtta bir özet yazdır


# --- Yardımcılar ---
def parse_device_from_topic(topic: str) -> str:
    """
    Topic'ten cihaz adını çıkar (ör: 'zigbee2mqtt/oturma_odasi/thermo' -> 'thermo').
    İhtiyacına göre değiştirebilirsin.
    """
    parts = [p for p in topic.split("/") if p]
    return parts[-1] if parts else ""


def to_float(x) -> Optional[float]:
    try:
        return float(x)
    except Exception:
        return None


# --- Global sayaçlar ---
total_msgs = 0
saved_rows = 0


# --- CSV hazırlığı ---
def ensure_csv_header(path: str, headers=HEADERS):
    exists = os.path.exists(path)
    f = open(path, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(f, fieldnames=headers)
    if not exists or os.path.getsize(path) == 0:
        writer.writeheader()
        f.flush()
    return f, writer


csv_file, csv_writer = ensure_csv_header(OUT_CSV)


# --- MQTT callback'leri ---
def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("[✅] MQTT broker'a bağlandı.")
        for t in TOPICS:
            client.subscribe(t)
            print(f"[🔔] Subscribed: {t}")
    else:
        print(f"[❌] Bağlantı hatası, kod: {rc}")


def on_message(client, userdata, msg):
    global total_msgs, saved_rows
    total_msgs += 1

    try:
        payload = json.loads(msg.payload.decode("utf-8", errors="ignore"))
    except json.JSONDecodeError:
        # JSON değilse atla
        return

    # Beklenen format: {"humidity": 43.8, "linkquality": 255, "temperature": 24}
    # dict değilse/boşsa atla
    if not isinstance(payload, dict) or not payload:
        return

    temperature  = to_float(payload.get("temperature"))
    humidity     = to_float(payload.get("humidity"))
    linkquality  = to_float(payload.get("linkquality"))

    # En az temperature veya humidity’den biri gelsin (linkquality opsiyonel)
    if temperature is None and humidity is None:
        return

    ts_iso = datetime.now(timezone.utc).isoformat()
    device = parse_device_from_topic(msg.topic)

    row = {
        "timestamp":   ts_iso,
        "topic":       msg.topic,
        "device":      device,
        "temperature": temperature if temperature is not None else "",
        "humidity":    humidity if humidity is not None else "",
        "linkquality": linkquality if linkquality is not None else "",
    }

    csv_writer.writerow(row)
    csv_file.flush()
    saved_rows += 1

    if saved_rows % PRINT_EVERY == 0:
        print(f"[💾] Kaydedilen satır: {saved_rows} (Toplam mesaj: {total_msgs})")


def main():
    client = mqtt.Client(protocol=mqtt.MQTTv311)
    if USERNAME and PASSWORD:
        client.username_pw_set(USERNAME, PASSWORD)

    client.on_connect = on_connect
    client.on_message = on_message

    print("[⏳] Bağlanılıyor…")
    client.connect(BROKER_HOST, BROKER_PORT)
    try:
        print("[📡] Dinleme başladı. Ctrl+C ile durdur.")
        client.loop_forever()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            client.disconnect()
        except Exception:
            pass
        csv_file.close()
        print("\n--- Özet ---")
        print(f"Toplam gelen mesaj: {total_msgs}")
        print(f"CSV'ye kaydedilen örnek: {saved_rows}")
        print(f"Dosya: {os.path.abspath(OUT_CSV)}")


if __name__ == "__main__":
    main()
