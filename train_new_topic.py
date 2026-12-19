"""Terminalde eğitim verisi toplar."""

from iot_anomaly.cli import stream
from iot_anomaly.readings import TRAIN_FIELDS
from iot_anomaly.settings import TRAIN_CSV
from iot_anomaly.storage import CsvLog

PRINT_EVERY = 20


def main():
    log = CsvLog(TRAIN_CSV, TRAIN_FIELDS)
    saved = 0

    def save(reading):
        nonlocal saved
        log.append(reading.as_row())
        saved += 1
        if saved % PRINT_EVERY == 0:
            print(f"[💾] Kaydedilen satır: {saved}")

    stream(save)
    print(f"\nKaydedilen satır: {saved}\nDosya: {TRAIN_CSV}")


if __name__ == "__main__":
    main()
