# Agentic AI for Safety Monitoring with Construction Risk Analytics

Final-year B.Tech Computer Science project.

## Quick start (Windows, VS Code)

Use Python 3.10 to 3.13 (64-bit). Anaconda is not needed.

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m database.init_db
python -m risk_engine.risk_model
python app.py
```

Open http://127.0.0.1:5000

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process RemoteSigned`
first, or use the Command Prompt terminal in VS Code.

Deploying to the internet (Render)? See **DEPLOYMENT.md**.

`python -m risk_engine.risk_model` should be run on your own machine, because a
saved scikit-learn model may not load under a different library version.

## Abstract

Construction sites have a high rate of accidents, and supervisors cannot watch
every worker all the time. This project analyses site images and recorded videos.
A YOLO model detects workers and protective equipment, ByteTrack follows each
worker across frames, and rules identify missing helmets, missing vests,
restricted-zone entry and closeness to machinery. Each incident receives a risk
score, and a five-agent LangGraph workflow explains it, recommends actions,
stores a report and alerts the supervisor through a Flask web application.

## Introduction

Personal protective equipment (PPE) reduces the severity of many site injuries,
but compliance is usually checked by walking around the site. Computer vision can
review footage and point the supervisor to the moments that need attention. The
system is a decision-support tool. It does not replace on-site safety staff.

## Problem statement

Manual monitoring is slow, covers only part of a site, and leaves few records.
A system is needed that finds likely safety violations in footage, ranks them by
risk and keeps evidence that a person can verify.

## Existing system

* Manual inspection and paper checklists.
* CCTV that records but is only reviewed after an accident.
* PPE detectors that draw boxes but do not track workers, rank risk or suggest action.

## Proposed system

* Detection of workers and PPE with YOLO.
* Per-video worker IDs with ByteTrack, so one violation is one incident, not hundreds.
* Rules with temporal confirmation to reduce false alarms.
* Risk score from 0 to 100 and a Random Forest demonstration model.
* Agent workflow for explanation, recommendation, reporting and notification.
* Dashboard, incident review and PDF/CSV reports.

## Objectives

1. Detect workers, helmets and safety vests in images and videos.
2. Track workers and link violations to tracking IDs.
3. Detect restricted-zone entry and image-space machinery proximity.
4. Score and classify risk in a way that can be explained.
5. Build a LangGraph workflow that works with or without an LLM.
6. Store everything in SQLite and present it in a web application.

## Technologies

Python, Ultralytics YOLO11n, OpenCV, ByteTrack, LangGraph, LangChain, Flask,
HTML/CSS/JavaScript, SQLite, scikit-learn, pandas, NumPy, Chart.js (stored in
`static/vendor`, so no internet is needed for charts), joblib, ReportLab and
imageio-ffmpeg (writes H.264 video that browsers can play).

## Dataset

[Ultralytics Construction-PPE](https://docs.ultralytics.com/datasets/detect/construction-ppe/),
CC BY 4.0, attribution: Ultralytics team. The download used here has 800 training
and 200 validation images. According to its README it mixes collected and
generated images.

Classes: helmet, gloves, vest, boots, goggles, Person, no_helmet, no_goggle,
no_gloves, no_boots, forklift, no_vest.

Only Person, helmet, no_helmet, vest, no_vest and forklift (as "machinery") are
used in safety rules. Other classes are shown but raise no incidents.
There are no classes for falls, climbing or other actions, so these are not detected.

The Roboflow Construction Site Safety dataset also works: its class names
(`Hardhat`, `NO-Hardhat`, `Safety Vest` and so on) are mapped in
`detection/detector.py`.

## System architecture

```
Browser (HTML, CSS, JS, Chart.js)
        |
Flask routes  --->  background job queue (one video at a time)
                          |
          OpenCV frames -> YOLO -> ByteTrack (persons only)
                          |
          PPE matching, zones, proximity, temporal confirmation
                          |
        LangGraph: Detection Analysis -> Risk Assessment ->
        Recommendation -> Reporting -> Notification (High/Critical only)
                          |
                       SQLite  --->  dashboard and reports
```

## Modules

| Folder | Purpose |
|---|---|
| `detection/` | Load YOLO, normalise class names, train, evaluate, command-line inference |
| `tracking/` | ByteTrack wrapper |
| `vision/` | Image and video processing, PPE matching, zones, violation confirmation, drawing |
| `risk_engine/` | Rule score, features, Random Forest |
| `agents/` | Shared state, five agents, LLM access, graph |
| `services/` | Uploads, jobs, analytics, reports |
| `routes/` | Pages, JSON API, report downloads |
| `database/` | Schema and query helpers |

### How a violation is decided

1. Each PPE box is assigned to one worker, based on the part of the body it covers.
2. A status is *missing* only if the model detects `no_helmet` or `no_vest`
   with at least the violation confidence. Nothing detected means *unknown*.
3. In video, the violation must appear in 4 of the last 10 analysed frames
   (adjustable). A single image needs one detection.
4. One incident is kept per worker ID and violation type. If it returns after a
   gap of 3 seconds, the occurrence count increases.
5. A worker is in a restricted zone when the bottom centre of the box is inside the polygon.
6. Proximity is the pixel gap between worker and machine boxes divided by worker
   height. **It is not a real distance.** Without camera calibration, a machine far
   behind a worker can appear close.

PPE compliance = frames judged *worn* / frames judged *worn or missing*.
Unknown frames are excluded, so always read it together with the worker table.
Statistics cover everything stored; deleting an upload removes its data.
An incident marked "false alarm" is still counted until it is deleted.

### Risk score

Points: no helmet 45, machinery proximity 45, restricted zone 40, no vest 25;
repeats +8 each (max 24); zone time +2 per second (max 20); near machinery +20;
other violations by the worker +8 each (max 24); required PPE also missing in a
zone or near machinery +10. The total is multiplied by
`0.7 + 0.3 x confidence` and limited to 0-100.

Low 0-24, Medium 25-49, High 50-74, Critical 75-100.

These weights were chosen for this project. They are not from a safety standard.

If `models/risk/risk_model.joblib` exists, a Random Forest predicts the category
probabilities and the score is the probability-weighted midpoint of the categories
(12, 37, 62, 87). Its training data is **synthetic**
(`data/processed/SYNTHETIC_risk_data.csv`): random incidents labelled by the rule
score plus noise. Its accuracy only measures how well it copies those rules.
Without the file, the rule score is used. Both values are stored.

### Agents

| Agent | Work |
|---|---|
| Detection Analysis | Validates the incident; invalid input ends the graph |
| Risk Assessment | Calls the risk engine and records the explanation |
| Safety Recommendation | LLM advice from the incident facts only, or templates |
| Incident Reporting | Saves incident, risk, recommendation and report |
| Supervisor Notification | Runs only for High and Critical risk |

The "agents" are specialised graph nodes. Only the recommendation node calls an
LLM; detection and scoring are deterministic on purpose. To enable the LLM, put
`OPENAI_API_KEY` in `.env` (any OpenAI-compatible server works through
`OPENAI_BASE_URL`). Incident facts, but no images, are then sent to that service.
The prompt forbids inventing facts, but LLM text should still be checked.

## Installation and use

1. Follow the quick start.
2. Optional: open **Settings** and draw restricted zones before uploading.
3. Upload on **Video Upload** or **Image Upload**.
4. Watch progress on the result page, then review incidents, recommendations,
   notifications and reports.

`data/sample_videos/` has a demo image (`sample_site.jpg`) and a short video
(`sample_pan.mp4`). The video is a moving crop
of one dataset photo (CC BY 4.0), so it tests the pipeline but is not real footage.
Because the photo is from the dataset's validation split, it is not an
independent test of accuracy.

Command-line detection:

```bat
python -m detection.inference photo.jpg --output annotated.jpg
```

### Model selection and CPU use

Put any `.pt` file in `models/yolo/` and choose it on the Settings page.
`yolo11n.pt` is the general pretrained model: it detects people for initial
testing but has no PPE classes. `ppe_best.pt` is the PPE model. CPU is the
default; raise "Analyse every Nth frame" to speed up long videos.

## Model training

```bat
python scripts\download_dataset.py
python scripts\prepare_dataset.py
python scripts\train_yolo.py --epochs 50 --imgsz 640 --batch 8
python -m detection.evaluator
```

On a CPU, 50 epochs at 640 takes many hours. Use `--imgsz 416` for a quicker run,
or train on a GPU (`--device 0`, which needs the CUDA build of PyTorch).
Training replaces `models/yolo/ppe_best.pt`.

Sample video from any photo:
`python scripts\create_demo_data.py --image photo.jpg`

## Database design

SQLite file `database/safety.db`. Every table has an integer primary key and a timestamp.

| Table | Contents | Foreign keys |
|---|---|---|
| videos | uploaded videos and images, status, progress | - |
| workers | tracked workers and PPE frame counts | video |
| detections | boxes per analysed frame | video |
| incidents | confirmed violations and evidence | video, worker |
| risk_assessments | score, category, method, explanation | incident |
| recommendations | priority, actions, source | incident |
| notifications | alerts and read state | incident |
| reports | agent reports and downloaded files | incident (optional) |
| restricted_zones | polygons as fractions of the frame | - |

Child rows are deleted with their parent. SQL is kept in `database/` and the
services, so a MySQL version would change `db.py`, the schema and SQLite-specific
functions such as `datetime('now')`.

## Testing

```bat
python -m pytest -v
```

Tests use a temporary folder, so your data is not touched. Model loading tests use
the real weights. Rule and pipeline tests use a fake detector with fixed boxes, so
they check the logic and not detection accuracy. The LLM path is tested with
LangChain's fake chat model.

## Results

### PPE model (`models/yolo/ppe_best.pt`)

YOLO11n, fine-tuned from COCO weights on the 800 training images, on a CPU, at
image size 416, batch 16. Training was planned for 30 epochs and stopped after 17
completed epochs, when gains had become small (log: `models/yolo/training_log.csv`).
Measured on the 200 validation images at image size 640:

| Class | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|
| **All** | **0.812** | **0.637** | **0.703** | **0.452** |
| helmet | 0.88 | 0.769 | 0.814 | 0.601 |
| gloves | 0.845 | 0.744 | 0.79 | 0.551 |
| vest | 0.91 | 0.865 | 0.911 | 0.649 |
| boots | 0.795 | 0.599 | 0.702 | 0.468 |
| goggles | 0.788 | 0.842 | 0.869 | 0.471 |
| Person | 0.869 | 0.869 | 0.909 | 0.657 |
| no_helmet | 0.751 | 0.521 | 0.596 | 0.321 |
| no_goggle | 1.0 | 0.018 | 0.156 | 0.028 |
| no_gloves | 0.816 | 0.547 | 0.624 | 0.346 |
| no_boots | 0.656 | 0.635 | 0.678 | 0.521 |
| forklift | 0.576 | 0.74 | 0.718 | 0.434 |
| no_vest | 0.854 | 0.495 | 0.665 | 0.378 |

At image size 416 the overall mAP50 is 0.653.

How to read this:

* These validation images were also used to pick the best checkpoint, and there is
  no separate test set, so real-world results are likely to be worse.
* `no_helmet` and `no_vest` have much lower recall than precision: **many real
  violations are missed**. No incident does not mean the site is safe.
* `no_goggle` is practically not detected.

### Risk model

Random Forest test accuracy about 0.81 on synthetic data. This is not a measure
of real risk prediction.


## Limitations

* The PPE model is small and was trained briefly; expect missed and wrong detections.
* No real accident data, so risk scores are indicative only.
* Tracking IDs are per video. Occlusion can split one worker into two IDs, which
  inflates the worker count and can duplicate incidents.
* Proximity and zones work in image space; zones need a fixed camera.
* Recorded files only, no live camera stream.
* No login system. The server listens only on your own computer; do not expose it.
* One analysis runs at a time. Jobs interrupted by closing the app are marked failed.
* Long videos create many detection rows.
* Ultralytics is AGPL-3.0 licensed; check this before any commercial use.

## Future enhancements

Live RTSP cameras, user accounts and roles, MySQL, camera calibration for real
distances, a larger site-specific dataset, pose-based fall detection, email or SMS
alerts, and risk labels collected from safety officers.

## Viva questions to prepare

* Why is "no detection" not treated as "no helmet"?
* How does ByteTrack use low-confidence boxes? (A second matching round keeps
  tracks alive through partial occlusion.)
* Why is the Random Forest accuracy not proof of real-world performance?
* What happens in the graph when risk is Low?
* What is the difference between precision, recall and mAP50?
# construction_safety_monitoring
