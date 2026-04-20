# Real-time posture and productivity monitor for desk workers

Real-time posture and productivity monitor for desk workers — built with Python, OpenCV, and MediaPipe.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![OpenCV](https://img.shields.io/badge/OpenCV-4.8+-green)
![MediaPipe](https://img.shields.io/badge/MediaPipe-0.10+-orange)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)

---

## What it does

OfficeAssistant watches you through your webcam and tracks two things simultaneously:

**Posture** — measures the angle between your ear and shoulder using MediaPipe's pose landmarks. If you slouch for more than 10 seconds, it sends a Windows desktop notification.

**Attention** — detects whether you're looking at the screen (face direction + head tilt). If you turn away or look down at your phone for too long, it registers as a distraction.

All of this feeds into a **state machine** that understands context — a 2-second slouch is ignored, a 30-second one triggers a warning. At the end of your session, it generates an **HTML dashboard** showing your focus score, posture warnings, and hourly productivity breakdown.

---

## Features

- Real-time skeleton overlay with 33 body landmarks
- Ear–shoulder angle measurement for posture detection
- Face direction tracking (left/right/up/down)
- 5-state machine: `WORKING` → `ATTENTION` → `WARNING` → `BREAK` → `LONG_BREAK`
- Interactive first-run calibration (adapts to your body and camera angle)
- CSV session logging (1 sample/second)
- Windows native toast notifications via `winotify`
- HTML dashboard with Chart.js (pie chart, hourly bar chart, focus score)
- Dark mode support

---

## Requirements

- Windows 10/11
- Python 3.10+
- Webcam

---

## Installation

**1. Clone the repository**

```bash
git clone https://github.com/YOUR_USERNAME/OfficeAssistant.git
cd OfficeAssistant
```

**2. Install dependencies**

```bash
pip install -r requirements.txt
```

**3. Download the MediaPipe model**

Download [`pose_landmarker_lite.task`](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task) and place it in the project root folder.

```
OfficeAssistant/
├── prototype.py
├── pose_landmarker_lite.task   ← here
└── ...
```

**4. Run**

Double-click `baslat.bat` — or from the terminal:

```bash
python prototype.py
```

---

## First run — calibration

On first launch, a calibration screen will guide you through 5 poses (center, left, right, up, down). This takes about 30 seconds and saves your personal thresholds to `calibration.json`.

Press `R` at any time to recalibrate.

---

## Controls

| Key | Action |
|-----|--------|
| `Q` | Quit and open today's dashboard |
| `R` | Restart calibration |

---

## Dashboard

After quitting, the dashboard opens automatically in your browser. You can also run it manually:

```bash
# Today's report
python dashboard/report.py

# Specific date
python dashboard/report.py 2026-04-21

# List available logs
python dashboard/report.py --list
```

Reports are saved to `logs/report_YYYY-MM-DD.html`.

---

## Project structure

```
OfficeAssistant/
├── analysis/
│   ├── calibrator.py       # Interactive calibration
│   ├── state_machine.py    # 5-state posture FSM
│   ├── logger.py           # CSV session logger
│   └── notifier.py         # Windows toast notifications
├── dashboard/
│   └── report.py           # HTML report generator
├── logs/                   # Session CSVs and HTML reports 
├── prototype.py            # Main application
├── baslat.bat              # Windows launcher
└── requirements.txt
```

---

## How it works

MediaPipe detects 33 body landmarks per frame at ~30 FPS. From these, two measurements are computed each frame:

**Posture angle** — `atan2(shoulder_y - ear_y, shoulder_x - ear_x)` gives the angle of the ear-to-shoulder vector. A well-aligned sitting posture produces a consistent angle range (calibrated per user). Deviation outside this range sets `posture_ok = False`.

**Face direction** — the ratio of nose displacement relative to the midpoint between ears, normalized by ear-to-ear distance. This is scale-invariant (works at any camera distance). Vertical head tilt uses the nose-to-shoulder midpoint ratio normalized by shoulder width.

Both values feed into a finite state machine that adds temporal context — short deviations are ignored, sustained ones trigger state transitions and notifications.

---

## Limitations

- Single person only (uses first detected skeleton)
- Requires consistent lighting for reliable detection
- Calibration should be redone if camera angle changes
- Windows only (notifications use `winotify`)

---

## Tech stack

- [OpenCV](https://opencv.org/) — camera capture and frame rendering
- [MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker) — pose landmark detection
- [winotify](https://github.com/versa-syahptr/winotify) — Windows toast notifications
- [Chart.js](https://www.chartjs.org/) — dashboard charts


