"""Başlığı doğrulanan CSV kayıtları."""

import csv
from datetime import datetime
from pathlib import Path


class CsvLog:
    """CSV'ye satır ekler. Dosyadaki başlık farklıysa eski dosyayı silmeden yeniden adlandırır."""

    def __init__(self, path, fields):
        self.path = Path(path)
        self.fields = list(fields)
        self.archived = None
        if self.path.exists() and self.path.stat().st_size:
            with open(self.path, newline="", encoding="utf-8") as f:
                header = next(csv.reader(f), [])
            if header != self.fields:
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                self.archived = self.path.with_name(f"{self.path.stem}.eski-{stamp}{self.path.suffix}")
                self.path.rename(self.archived)

    def append(self, row: dict):
        is_new = not self.path.exists() or self.path.stat().st_size == 0
        with open(self.path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.fields, extrasaction="ignore")
            if is_new:
                writer.writeheader()
            writer.writerow({k: "" if v is None or v != v else v for k, v in row.items()})
