"""
Oturum Loglayıcı — OfficeAssistant

Her saniye CSV'ye durum bilgisi yazar.
Dosya adı: logs/session_YYYY-MM-DD.csv

C++ karşılığı: std::ofstream + csv satır yazma
"""

import csv
import time
from pathlib import Path
from datetime import datetime


class SessionLogger:
    """CSV tabanlı oturum loglayıcı."""

    def __init__(self, log_dir: Path = None):
        if log_dir is None:
            log_dir = Path(__file__).parent.parent / "logs"

        log_dir = Path(log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)

        today = datetime.now().strftime("%Y-%m-%d")
        self.filepath = log_dir / f"session_{today}.csv"
        self._last_log_time = 0
        self._log_interval  = 1.0

        file_exists = self.filepath.exists()
        self._file   = open(self.filepath, "a", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)

        if not file_exists:
            self._writer.writerow([
                "timestamp", "durum", "postur_aci", "yuz_yonu",
                "sapma_yuzde", "head_tilt", "fps"
            ])
            self._file.flush()

    def log(self, durum: str, postur_aci: float, yuz_yonu: str,
            sapma_yuzde: float, head_tilt: str, fps: float = 0):
        now = time.time()
        if now - self._last_log_time < self._log_interval:
            return

        self._last_log_time = now
        self._writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            durum,
            int(postur_aci),
            yuz_yonu,
            int(sapma_yuzde),
            head_tilt,
            int(fps),
        ])
        self._file.flush()

    def close(self):
        if self._file and not self._file.closed:
            self._file.close()

    def __del__(self):
        self.close()