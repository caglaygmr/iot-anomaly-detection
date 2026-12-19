"""Sensörün normal davranışını kullanıcıya iş bırakmadan öğrenir.

Ölçümler sürekli biriktirilir. İlk model FIRST_ROWS ölçümde eğitilir, veri iki katına
çıktıkça yenilenir; böylece gece/gündüz ve mevsim değişimleri de zamanla öğrenilir.
"""

import os

from .readings import TRAIN_FIELDS
from .storage import CsvLog
from .training import ModelError, load_model

FIRST_ROWS = 200
MAX_ROWS = 20000  # bu sınıra gelince eski yarı atılır


class Learner:
    def __init__(self, folder):
        self.csv_path = folder / "readings.csv"
        self.model_path = folder / "model.pkl"
        self.log = CsvLog(self.csv_path, TRAIN_FIELDS)
        self.rows = max(len(self._lines()) - 1, 0)
        try:
            self.model = load_model(self.model_path)
        except ModelError:
            self.model = None
        self.next_train = self._target(self.model["rows"]) if self.model else FIRST_ROWS

    def _lines(self):
        try:
            return self.csv_path.read_text(encoding="utf-8").splitlines(keepends=True)
        except FileNotFoundError:
            return []

    @staticmethod
    def _target(trained_rows):
        return min(max(trained_rows * 2, FIRST_ROWS), MAX_ROWS)

    @property
    def progress(self) -> int:
        """İlk öğrenmenin yüzdesi."""
        return min(100, self.rows * 100 // self.next_train)

    def add(self, reading) -> bool:
        """Ölçümü saklar; yeniden eğitim zamanı geldiyse True döndürür."""
        self.log.append(reading.as_row())
        self.rows += 1
        return self.rows >= self.next_train

    def trained(self):
        """Arka planda eğitilen modeli devreye alır."""
        self.model = load_model(self.model_path)
        if self.rows >= MAX_ROWS:
            lines = self._lines()
            kept = lines[:1] + lines[1:][-(MAX_ROWS // 2):]
            tmp = self.csv_path.with_suffix(".tmp")
            tmp.write_text("".join(kept), encoding="utf-8")
            os.replace(tmp, self.csv_path)
            self.rows = len(kept) - 1
        self.next_train = self._target(self.rows)

    def failed(self):
        self.next_train = self.rows + FIRST_ROWS
