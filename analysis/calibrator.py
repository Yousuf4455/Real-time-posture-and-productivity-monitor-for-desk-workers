"""
Kalibrasyon Modülü — OfficeAssistant

İlk çalıştırmada kullanıcıdan yön verileri toplar,
eşik değerlerini hesaplar ve calibration.json'a kaydeder.
"R" tuşuyla yeniden kalibre edilebilir.

C++ karşılığı: struct CalibrationData + nlohmann/json
"""

import json
import math
import time
import cv2
from pathlib import Path
from datetime import datetime


CALIBRATION_STEPS = [
    {"key": "center", "instruction": "Duz bakin (ekrana bakin)", "duration": 3},
    {"key": "left",   "instruction": "Sola bakin",               "duration": 3},
    {"key": "right",  "instruction": "Saga bakin",               "duration": 3},
    {"key": "up",     "instruction": "Yukari bakin",             "duration": 3},
    {"key": "down",   "instruction": "Asagi bakin",              "duration": 3},
]

# Landmark indeksleri
NOSE           = 0
LEFT_EAR       = 7
RIGHT_EAR      = 8
LEFT_SHOULDER  = 11
RIGHT_SHOULDER = 12


class Calibrator:
    """İnteraktif kalibrasyon yöneticisi."""

    def __init__(self, calibration_path: Path = None):
        if calibration_path is None:
            # analysis/ klasöründen bir üst dizin = proje kökü
            self.calibration_path = Path(__file__).parent.parent / "calibration.json"
        else:
            self.calibration_path = Path(calibration_path)

        self.data = None
        self._collecting = False
        self._current_step = 0
        self._step_start_time = 0
        self._samples = {}
        self._countdown_start = 0
        self._waiting_for_ready = True

    # ─── Dosya İşlemleri ─────────────────────────────────────────

    def has_calibration(self) -> bool:
        return self.calibration_path.exists()

    def load(self) -> dict | None:
        if not self.has_calibration():
            return None
        try:
            self.data = json.loads(self.calibration_path.read_text(encoding="utf-8"))
            return self.data
        except (json.JSONDecodeError, IOError):
            return None

    def save(self, data: dict):
        data["calibrated_at"] = datetime.now().isoformat()
        self.calibration_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        self.data = data

    # ─── Kalibrasyon Akışı ───────────────────────────────────────

    def start_calibration(self):
        self._collecting = True
        self._current_step = 0
        self._samples = {step["key"]: [] for step in CALIBRATION_STEPS}
        self._waiting_for_ready = True
        self._countdown_start = time.time()

    def is_calibrating(self) -> bool:
        return self._collecting

    def update(self, frame, landmarks, genislik, yukseklik) -> bool:
        if not self._collecting:
            return False

        step = CALIBRATION_STEPS[self._current_step]
        now = time.time()

        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (genislik, yukseklik), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

        cv2.putText(frame, "KALIBRASYON", (genislik // 2 - 150, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)

        progress = self._current_step / len(CALIBRATION_STEPS)
        bar_w = genislik - 100
        cv2.rectangle(frame, (50, 70), (50 + bar_w, 90), (80, 80, 80), -1)
        cv2.rectangle(frame, (50, 70), (50 + int(bar_w * progress), 90), (0, 255, 128), -1)

        step_text = f"Adim {self._current_step + 1}/{len(CALIBRATION_STEPS)}"
        cv2.putText(frame, step_text, (genislik // 2 - 80, 130),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2)

        if self._waiting_for_ready:
            elapsed = now - self._countdown_start
            remaining = max(0, 2.0 - elapsed)

            cv2.putText(frame, step["instruction"],
                        (genislik // 2 - 200, yukseklik // 2 - 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2)
            cv2.putText(frame, f"Basliyor: {remaining:.1f}s",
                        (genislik // 2 - 120, yukseklik // 2 + 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 0), 2)

            if elapsed >= 2.0:
                self._waiting_for_ready = False
                self._step_start_time = time.time()
            return False

        elapsed = now - self._step_start_time
        remaining = max(0, step["duration"] - elapsed)

        cv2.putText(frame, step["instruction"],
                    (genislik // 2 - 200, yukseklik // 2 - 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
        cv2.putText(frame, f"Toplaniyor: {remaining:.1f}s",
                    (genislik // 2 - 120, yukseklik // 2 + 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 128), 2)

        if landmarks is not None:
            sample = self._extract_sample(landmarks)
            self._samples[step["key"]].append(sample)

        if elapsed >= step["duration"]:
            self._current_step += 1
            if self._current_step >= len(CALIBRATION_STEPS):
                self._collecting = False
                cal_data = self._compute_thresholds()
                self.save(cal_data)
                cv2.putText(frame, "Kalibrasyon Tamamlandi!",
                            (genislik // 2 - 250, yukseklik // 2 + 80),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
                return True
            else:
                self._waiting_for_ready = True
                self._countdown_start = time.time()

        return False

    # ─── Veri Çıkarma ────────────────────────────────────────────

    def _extract_sample(self, landmarks) -> dict:
        burun_x     = landmarks[NOSE].x
        burun_y     = landmarks[NOSE].y
        sol_kulak_x = landmarks[LEFT_EAR].x
        sag_kulak_x = landmarks[RIGHT_EAR].x

        kulak_mesafe = abs(sol_kulak_x - sag_kulak_x)
        kulak_orta_x = (sol_kulak_x + sag_kulak_x) / 2

        sapma_orani = (burun_x - kulak_orta_x) / kulak_mesafe if kulak_mesafe > 0.01 else 0

        omuz_orta_y  = (landmarks[LEFT_SHOULDER].y + landmarks[RIGHT_SHOULDER].y) / 2
        omuz_genislik = abs(landmarks[LEFT_SHOULDER].x - landmarks[RIGHT_SHOULDER].x)
        dikey_oran   = (omuz_orta_y - burun_y) / omuz_genislik if omuz_genislik > 0.01 else 0

        kulak_y = landmarks[RIGHT_EAR].y
        omuz_x  = landmarks[RIGHT_SHOULDER].x
        omuz_y  = landmarks[RIGHT_SHOULDER].y
        kulak_x = landmarks[RIGHT_EAR].x
        aci = abs(math.degrees(math.atan2(omuz_y - kulak_y, omuz_x - kulak_x)))

        return {
            "sapma_orani":    sapma_orani,
            "dikey_oran":     dikey_oran,
            "posture_angle":  aci,
        }

    # ─── Eşik Hesaplama ──────────────────────────────────────────

    def _compute_thresholds(self) -> dict:
        def avg(samples, key):
            vals = [s[key] for s in samples if s[key] != 0]
            return sum(vals) / len(vals) if vals else 0

        center = self._samples["center"]
        left   = self._samples["left"]
        right  = self._samples["right"]
        up     = self._samples["up"]
        down   = self._samples["down"]

        center_sapma  = avg(center, "sapma_orani")
        center_dikey  = avg(center, "dikey_oran")
        center_angle  = avg(center, "posture_angle")

        left_max   = avg(left,  "sapma_orani")
        right_max  = avg(right, "sapma_orani")
        up_dikey   = avg(up,    "dikey_oran")
        down_dikey = avg(down,  "dikey_oran")

        left_range  = abs(left_max  - center_sapma)
        right_range = abs(right_max - center_sapma)
        avg_range   = (left_range + right_range) / 2

        up_range   = abs(up_dikey   - center_dikey)
        down_range = abs(down_dikey - center_dikey)

        return {
            "center_sapma":            round(center_sapma, 4),
            "left_max_sapma":          round(left_max, 4),
            "right_max_sapma":         round(right_max, 4),
            "center_dikey_oran":       round(center_dikey, 4),
            "up_dikey_oran":           round(up_dikey, 4),
            "down_dikey_oran":         round(down_dikey, 4),
            "posture_angle_good":      round(center_angle, 1),
            "sapma_warning_threshold": round(avg_range * 0.60, 4),
            "sapma_danger_threshold":  round(avg_range * 0.80, 4),
            "tilt_up_threshold":       round(center_dikey + up_range   * 0.70, 4),
            "tilt_down_threshold":     round(center_dikey - down_range * 0.70, 4),
            "posture_good_min":        round(center_angle - 15, 1),
            "posture_good_max":        round(center_angle + 15, 1),
        }

    # ─── Yardımcı ────────────────────────────────────────────────

    def get_thresholds(self) -> dict:
        if self.data:
            return self.data
        return {
            "center_sapma":            0,
            "sapma_warning_threshold": 0.25,
            "sapma_danger_threshold":  0.40,
            "center_dikey_oran":       1.3,
            "tilt_up_threshold":       1.8,
            "tilt_down_threshold":     0.8,
            "posture_good_min":        100,
            "posture_good_max":        125,
            "posture_angle_good":      112,
        }