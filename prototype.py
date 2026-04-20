"""
OfficeAssistant — Ana Uygulama

Özellikler:
  - İskelet tespiti (MediaPipe PoseLandmarker)
  - Postür analizi (kulak-omuz açısı)
  - Yüz yönü tespiti (sol/sağ sapma)
  - Yukarı/aşağı bakma tespiti (dikey oran)
  - Durum makinesi (CALISMA/DIKKAT/UYARI/MOLA)
  - CSV loglama
  - Masaüstü bildirimleri (winotify)
  - İnteraktif kalibrasyon (ilk çalıştırma + R tuşu)

Kontroller:
  Q → Çıkış + Rapor
  R → Yeniden kalibrasyon
"""

import cv2
import mediapipe as mp
import math
import sys
import time
from pathlib import Path

from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from analysis.calibrator import Calibrator
from analysis.state_machine import PostureStateMachine
from analysis.logger import SessionLogger
from analysis.notifier import DesktopNotifier

# ── Proje kökü — tüm yollar buradan türetilir ──────────────────────────────
PROJECT_ROOT = Path(__file__).parent

# ── Model yükleme ───────────────────────────────────────────────────────────
model_path = PROJECT_ROOT / "pose_landmarker_lite.task"
with open(model_path, "rb") as f:
    model_data = f.read()

base_options = python.BaseOptions(model_asset_buffer=model_data)
options = vision.PoseLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    min_pose_detection_confidence=0.5,
    min_tracking_confidence=0.5,
)

# ── Landmark indeksleri ─────────────────────────────────────────────────────
NOSE           = 0
LEFT_EAR       = 7
RIGHT_EAR      = 8
LEFT_SHOULDER  = 11
RIGHT_SHOULDER = 12

CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 7),
    (0, 4), (4, 5), (5, 6), (6, 8),
    (9, 10),
    (11, 12),
    (11, 13), (13, 15),
    (12, 14), (14, 16),
    (11, 23), (12, 24),
    (23, 24),
    (23, 25), (25, 27),
    (24, 26), (26, 28),
]

# ── Modülleri başlat ────────────────────────────────────────────────────────
landmarker  = vision.PoseLandmarker.create_from_options(options)
calibrator  = Calibrator()
state_machine = PostureStateMachine(dikkat_timeout=10.0, mola_timeout=300.0)
logger      = SessionLogger(log_dir=PROJECT_ROOT / "logs")
notifier    = DesktopNotifier(cooldown=60.0)

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Kamera açılamadı!")
    sys.exit(1)

print("═" * 50)
print("  OfficeAssistant — Başlatılıyor")
print("  Q → Çıkış + Rapor  |  R → Yeniden Kalibrasyon")
print("═" * 50)

# ── Kalibrasyon kontrolü ────────────────────────────────────────────────────
if calibrator.has_calibration():
    calibrator.load()
    print(f"[✓] Kalibrasyon yüklendi")
else:
    print("[!] Kalibrasyon bulunamadı — başlatılıyor...")
    calibrator.start_calibration()

# ── FPS sayacı ──────────────────────────────────────────────────────────────
fps_counter    = 0
fps_start_time = time.time()
current_fps    = 0.0
start_time     = time.time()

# ═══════════════════════════════════════════════════════════════════════════
# ANA DÖNGÜ
# ═══════════════════════════════════════════════════════════════════════════

while True:
    success, frame = cap.read()
    if not success:
        break

    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image  = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

    frame_timestamp_ms = int((time.time() - start_time) * 1000)
    results = landmarker.detect_for_video(mp_image, frame_timestamp_ms)

    yukseklik, genislik, _ = frame.shape

    # FPS
    fps_counter += 1
    fps_elapsed = time.time() - fps_start_time
    if fps_elapsed >= 1.0:
        current_fps    = fps_counter / fps_elapsed
        fps_counter    = 0
        fps_start_time = time.time()

    landmarks = results.pose_landmarks[0] if results.pose_landmarks else None

    # ── Kalibrasyon modu ────────────────────────────────────────────────────
    if calibrator.is_calibrating():
        done = calibrator.update(frame, landmarks, genislik, yukseklik)
        if done:
            print("[✓] Kalibrasyon tamamlandı!")

        cv2.putText(frame, f"FPS: {int(current_fps)}", (genislik - 130, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow("OfficeAssistant", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        continue

    # ── Normal mod ──────────────────────────────────────────────────────────
    thresholds = calibrator.get_thresholds()

    postur_aci    = 0
    sapma_yuzde   = 0
    yon_mesaj     = "YOK"
    head_tilt_msg = "YOK"
    posture_ok    = True
    head_tilt_ok  = True
    face_visible  = False
    face_direction_ok = True

    if landmarks:
        face_visible = True

        # İskelet çiz
        for s, e in CONNECTIONS:
            if s < len(landmarks) and e < len(landmarks):
                x1 = int(landmarks[s].x * genislik)
                y1 = int(landmarks[s].y * yukseklik)
                x2 = int(landmarks[e].x * genislik)
                y2 = int(landmarks[e].y * yukseklik)
                cv2.line(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        for lm in landmarks:
            cv2.circle(frame, (int(lm.x * genislik), int(lm.y * yukseklik)), 4, (0, 255, 0), -1)

        # 1. Postür analizi
        kulak_x = int(landmarks[RIGHT_EAR].x * genislik)
        kulak_y = int(landmarks[RIGHT_EAR].y * yukseklik)
        omuz_x  = int(landmarks[RIGHT_SHOULDER].x * genislik)
        omuz_y  = int(landmarks[RIGHT_SHOULDER].y * yukseklik)

        cv2.circle(frame, (kulak_x, kulak_y), 10, (0, 0, 255), -1)
        cv2.circle(frame, (omuz_x, omuz_y),   10, (255, 0, 0), -1)
        cv2.line(frame, (kulak_x, kulak_y), (omuz_x, omuz_y), (0, 255, 255), 2)

        postur_aci = abs(math.degrees(math.atan2(omuz_y - kulak_y, omuz_x - kulak_x)))
        good_min   = thresholds.get("posture_good_min", 100)
        good_max   = thresholds.get("posture_good_max", 125)

        if good_min < postur_aci < good_max:
            postur_renk, postur_mesaj, posture_ok = (0, 255, 0),   "Dik Oturus",    True
        elif postur_aci > (good_min - 20):
            postur_renk, postur_mesaj, posture_ok = (0, 165, 255), "Dikkat Et",     False
        else:
            postur_renk, postur_mesaj, posture_ok = (0, 0, 255),   "Duzgun Otur!",  False

        # 2. Yüz yönü (sol/sağ)
        burun_x     = landmarks[NOSE].x
        sol_kulak_x = landmarks[LEFT_EAR].x
        sag_kulak_x = landmarks[RIGHT_EAR].x
        kulak_mesafe = abs(sol_kulak_x - sag_kulak_x)
        kulak_orta_x = (sol_kulak_x + sag_kulak_x) / 2
        sapma_orani  = (burun_x - kulak_orta_x) / kulak_mesafe if kulak_mesafe > 0.01 else 0
        sapma_yuzde  = abs(sapma_orani) * 100

        sapma_warn   = thresholds.get("sapma_warning_threshold", 0.25) * 100
        sapma_danger = thresholds.get("sapma_danger_threshold",  0.40) * 100

        if sapma_yuzde < sapma_warn:
            yon_renk, yon_mesaj = (0, 255, 0),   "Ekrana Bakiyor"
        elif sapma_yuzde < sapma_danger:
            yon_renk = (0, 165, 255)
            yon_mesaj = "Sola Donuyor" if sapma_orani > 0 else "Saga Donuyor"
        else:
            yon_renk = (0, 0, 255)
            yon_mesaj = "Sola Bakiyor!" if sapma_orani > 0 else "Saga Bakiyor!"

        burun_px = int(burun_x * genislik)
        burun_py = int(landmarks[NOSE].y * yukseklik)
        cv2.circle(frame, (burun_px, burun_py), 8, yon_renk, -1)

        # 3. Yukarı/aşağı bakma
        burun_y_norm  = landmarks[NOSE].y
        omuz_orta_y   = (landmarks[LEFT_SHOULDER].y + landmarks[RIGHT_SHOULDER].y) / 2
        omuz_genislik = abs(landmarks[LEFT_SHOULDER].x - landmarks[RIGHT_SHOULDER].x)
        dikey_oran    = (omuz_orta_y - burun_y_norm) / omuz_genislik if omuz_genislik > 0.01 else 0

        tilt_up   = thresholds.get("tilt_up_threshold",   1.8)
        tilt_down = thresholds.get("tilt_down_threshold",  0.8)

        if dikey_oran > tilt_up:
            tilt_renk, head_tilt_msg, head_tilt_ok = (0, 0, 255), "Yukari Bakiyor!", False
        elif dikey_oran < tilt_down:
            tilt_renk, head_tilt_msg, head_tilt_ok = (0, 0, 255), "Asagi Bakiyor!",  False
        else:
            tilt_renk, head_tilt_msg, head_tilt_ok = (0, 255, 0), "Normal",          True

        # 4. Durum makinesi
        face_direction_ok = (sapma_yuzde < sapma_warn)
        state, notification_msg = state_machine.update(
            posture_ok=posture_ok, face_visible=face_visible, head_tilt_ok=head_tilt_ok, face_direction_ok=face_direction_ok
        )
        if notification_msg:
            notifier.notify("OfficeAssistant", notification_msg)

        state_color, state_text = state_machine.get_state_display()

        # 5. Ekrana yaz
        cv2.putText(frame, f"Aci: {int(postur_aci)}",      (10, 40),  cv2.FONT_HERSHEY_SIMPLEX, 0.9, postur_renk, 2)
        cv2.putText(frame, postur_mesaj,                    (10, 75),  cv2.FONT_HERSHEY_SIMPLEX, 0.9, postur_renk, 2)
        cv2.putText(frame, f"Yon: {yon_mesaj}",             (10, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.9, yon_renk,    2)
        cv2.putText(frame, f"Sapma: %{int(sapma_yuzde)}",  (10, 155), cv2.FONT_HERSHEY_SIMPLEX, 0.7, yon_renk,    2)
        cv2.putText(frame, f"Bas: {head_tilt_msg}",         (10, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.9, tilt_renk,   2)
        cv2.putText(frame, f"Dikey: {dikey_oran:.2f}",      (10, 235), cv2.FONT_HERSHEY_SIMPLEX, 0.7, tilt_renk,   2)
        cv2.putText(frame, f"Durum: {state_text}",          (genislik - 350, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, state_color, 2)
        cv2.putText(frame, f"FPS: {int(current_fps)}",      (genislik - 150, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"Bildirim: {notifier.get_notification_count()}", (genislik - 200, 115), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)

        # 6. Loglama
        logger.log(durum=state, postur_aci=postur_aci, yuz_yonu=yon_mesaj,
                   sapma_yuzde=sapma_yuzde, head_tilt=head_tilt_msg, fps=current_fps)

    else:
        cv2.putText(frame, "Kisi tespit edilemedi", (10, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (128, 128, 128), 2)

        state, notification_msg = state_machine.update(
            posture_ok=True, face_visible=False, head_tilt_ok=True
        )
        if notification_msg:
            notifier.notify("OfficeAssistant", notification_msg)

        state_color, state_text = state_machine.get_state_display()
        cv2.putText(frame, f"Durum: {state_text}", (genislik - 350, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, state_color, 2)
        cv2.putText(frame, f"FPS: {int(current_fps)}", (genislik - 150, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        logger.log(durum=state, postur_aci=0, yuz_yonu="YOK",
                   sapma_yuzde=0, head_tilt="YOK", fps=current_fps)

    cv2.putText(frame, "Q: Cikis | R: Yeniden Kalibrasyon",
                (10, yukseklik - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)
    cv2.imshow("OfficeAssistant", frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        break
    elif key == ord("r"):
        print("[!] Yeniden kalibrasyon başlatılıyor...")
        calibrator.start_calibration()

# ═══════════════════════════════════════════════════════════════════════════
# KAPAT
# ═══════════════════════════════════════════════════════════════════════════

cap.release()
cv2.destroyAllWindows()
landmarker.close()
logger.close()
print(f"\nProgram kapatıldı. Toplam bildirim: {notifier.get_notification_count()}")

# ── Rapor ───────────────────────────────────────────────────────────────────
print("➤ Bugünün raporu hazırlanıyor...")
report_script = PROJECT_ROOT / "dashboard" / "report.py"

if report_script.exists():
    import subprocess
    try:
        subprocess.run([sys.executable, str(report_script)], check=True)
    except subprocess.CalledProcessError as e:
        print(f"[UYARI] Rapor oluşturulamadı: {e}")
else:
    print(f"[UYARI] {report_script} bulunamadı.")