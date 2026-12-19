"""Dosya yolları ve .env içindeki MQTT bağlantı ayarları."""

import hashlib
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

APP_NAME = "IoT Anomali"
KEYS = ("MQTT_HOST", "MQTT_PORT", "MQTT_USERNAME", "MQTT_PASSWORD", "MQTT_TOPICS", "MQTT_TLS")


def data_dir() -> Path:
    """Ayar, veri ve model klasörü: geliştirmede proje klasörü, paketlenmiş uygulamada kullanıcı klasörü."""
    if os.getenv("IOT_ANOMALY_HOME"):
        path = Path(os.environ["IOT_ANOMALY_HOME"]).expanduser()
    elif not getattr(sys, "frozen", False):
        path = Path(__file__).resolve().parent.parent
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / APP_NAME
    elif sys.platform == "win32":
        path = Path(os.environ["APPDATA"]) / APP_NAME
    else:
        path = Path.home() / ".local" / "share" / "iot-anomali"
    path.mkdir(parents=True, exist_ok=True)
    return path


DATA_DIR = data_dir()
ENV_PATH = DATA_DIR / ".env"
TRAIN_CSV = DATA_DIR / "train_newtopic.csv"
MODEL_PATH = DATA_DIR / "model.pkl"
ANOMALY_LOG = DATA_DIR / "anomalies_log.csv"
NORMAL_LOG = DATA_DIR / "normals_log.csv"


@dataclass
class Settings:
    host: str = ""
    port: int = 1883
    username: str = ""
    password: str = field(default="", repr=False)
    topics: list = field(default_factory=list)
    tls: bool = False

    def problem(self) -> str:
        """Eksik ayar varsa açıklaması, yoksa boş metin."""
        if not self.host:
            return "Sunucu adresini gir."
        if not self.topics:
            return "Sensörün yayın adını (topic) gir."
        return ""


def sensor_dir(settings: Settings) -> Path:
    """Her bağlantının öğrendikleri ayrı klasörde durur; başka sensöre geçince karışmaz."""
    identity = "\n".join([settings.host.lower(), str(settings.port), *sorted(settings.topics)])
    path = DATA_DIR / "sensors" / hashlib.sha256(identity.encode()).hexdigest()[:16]
    path.mkdir(parents=True, exist_ok=True)
    return path


def split_topics(text: str) -> list:
    return [t.strip() for t in text.split(",") if t.strip()]


def load_settings(path: Path = None) -> Settings:
    path = path or ENV_PATH
    values = {k: v or "" for k, v in dotenv_values(path, interpolate=False).items()}
    values.update({k: os.environ[k] for k in KEYS if k in os.environ})
    port = values.get("MQTT_PORT", "").strip()
    return Settings(
        host=values.get("MQTT_HOST", "").strip(),
        port=int(port) if port.isdigit() else 1883,
        username=values.get("MQTT_USERNAME", ""),
        password=values.get("MQTT_PASSWORD", ""),
        topics=split_topics(values.get("MQTT_TOPICS", "")),
        tls=values.get("MQTT_TLS", "").strip().lower() in ("1", "true", "evet"),
    )


def save_settings(settings: Settings, path: Path = None) -> None:
    """Ayarları yalnızca kullanıcının okuyabildiği .env dosyasına yazar; diğer satırları korur."""
    path = path or ENV_PATH

    def quote(value) -> str:
        return "'" + str(value).replace("\\", "\\\\").replace("'", "\\'") + "'"

    kept = []
    if path.exists():
        kept = [
            line for line in path.read_text(encoding="utf-8").splitlines()
            if line.split("=", 1)[0].strip() not in KEYS
        ]
    values = (settings.host, settings.port, settings.username, settings.password, ",".join(settings.topics),
              int(settings.tls))
    lines = kept + [f"{key}={quote(value)}" for key, value in zip(KEYS, values)]

    tmp = path.with_name(path.name + ".tmp")
    tmp.unlink(missing_ok=True)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, path)
