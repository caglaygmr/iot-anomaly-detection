"""Terminalde canlı anomali tespiti."""

from iot_anomaly.cli import stream
from iot_anomaly.detector import Detector, ResultLogger
from iot_anomaly.rules import describe
from iot_anomaly.settings import ANOMALY_LOG, MODEL_PATH, NORMAL_LOG
from iot_anomaly.training import ModelError, load_model


def main():
    try:
        detector = Detector(load_model(MODEL_PATH))
    except ModelError as e:
        raise SystemExit(f"{e} Çalıştır: python fit_model.py")
    logger = ResultLogger(ANOMALY_LOG, NORMAL_LOG)

    def report(result):
        logger.write(result)
        tag = f"[🚨] {describe(result.reasons)}" if result.anomaly else "[OK]"
        score = "" if result.score is None else f" skor={result.score:.4f}"
        print(f"{result.ts.isoformat()} {result.device} {tag}{score}")

    def check_timeouts():
        for result in detector.check_timeouts():
            report(result)

    stream(lambda reading: report(detector.process(reading)), check_timeouts)


if __name__ == "__main__":
    main()
