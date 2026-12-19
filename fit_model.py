"""Toplanan veriyle modeli eğitir."""

from iot_anomaly.settings import MODEL_PATH, TRAIN_CSV
from iot_anomaly.training import ModelError, train_from_csv


def main():
    try:
        blob = train_from_csv(TRAIN_CSV, MODEL_PATH)
    except ModelError as e:
        raise SystemExit(str(e))
    print(f"[✅] {blob['rows']} satır, {blob['devices']} cihaz ile eğitildi: {', '.join(blob['num_cols'])}")


if __name__ == "__main__":
    main()
