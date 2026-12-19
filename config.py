# config.py
# MQTT bağlantı bilgilerini .env dosyasından (veya ortam değişkenlerinden) okur.

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"{name} tanımlı değil. .env.example dosyasını .env olarak kopyalayıp doldur.")
    return value


BROKER_HOST = _required("MQTT_HOST")
BROKER_PORT = int(os.getenv("MQTT_PORT") or 1883)
USERNAME = os.getenv("MQTT_USERNAME") or None
PASSWORD = os.getenv("MQTT_PASSWORD") or None
TOPICS = [t.strip() for t in _required("MQTT_TOPICS").split(",") if t.strip()]
