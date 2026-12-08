import json
import logging
import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Server-safe Ultralytics behaviour. These must be set before ultralytics is
# imported (config is imported first by app.py). setdefault() keeps any value
# you set yourself.
os.environ.setdefault("YOLO_AUTOINSTALL", "False")   # never pip-install at runtime
os.environ.setdefault("YOLO_OFFLINE", "True")        # all weights ship with the repo
os.environ.setdefault("YOLO_VERBOSE", "False")
os.environ.setdefault("YOLO_CONFIG_DIR", os.path.join(tempfile.gettempdir(), "Ultralytics"))

logger = logging.getLogger("config")

DATA_DIR = Path(os.getenv("SAFETY_DATA_DIR", BASE_DIR))
DATABASE_PATH = DATA_DIR / "database" / "safety.db"
UPLOAD_DIR = DATA_DIR / "uploads"
IMAGE_DIR = UPLOAD_DIR / "images"
VIDEO_DIR = UPLOAD_DIR / "videos"
EVIDENCE_DIR = UPLOAD_DIR / "evidence"
RESULT_DIR = UPLOAD_DIR / "results"
REPORT_DIR = DATA_DIR / "reports"
SETTINGS_PATH = DATA_DIR / "data" / "settings.json"

YOLO_DIR = BASE_DIR / "models" / "yolo"
RISK_MODEL_PATH = BASE_DIR / "models" / "risk" / "risk_model.joblib"

PROJECT_TITLE = "Agentic AI for Safety Monitoring with Construction Risk Analytics"
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "bmp"}
VIDEO_EXTENSIONS = {"mp4", "avi", "mov", "mkv"}
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "300"))
# 0 = no limit (local use). The Render blueprint sets a limit because analysis
# runs on a small CPU and a very long video would block the queue for everyone.
MAX_VIDEO_SECONDS = int(os.getenv("MAX_VIDEO_SECONDS", "0"))

DEFAULT_SETTINGS = {
    "model_file": "ppe_best.pt" if (YOLO_DIR / "ppe_best.pt").exists() else "yolo11n.pt",
    "device": "cpu",
    "image_size": 640,
    # boxes below this are not shown or counted
    "confidence": 0.35,
    # a "missing PPE" box must reach this before it can become a violation
    "violation_confidence": 0.45,
    "frame_stride": 2,
    # processed frames a violation must be seen in (within the last 10)
    "confirm_frames": 4,
    # gap after which the same violation counts as a repeat
    "repeat_gap_seconds": 3.0,
    # box gap / worker height below which a worker is "near" machinery
    "proximity_ratio": 0.5,
}


def ensure_folders():
    folders = [DATABASE_PATH.parent, IMAGE_DIR, VIDEO_DIR, EVIDENCE_DIR,
               RESULT_DIR, REPORT_DIR, SETTINGS_PATH.parent]
    for folder in folders:
        folder.mkdir(parents=True, exist_ok=True)


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    if SETTINGS_PATH.exists():
        try:
            settings.update(json.loads(SETTINGS_PATH.read_text()))
        except (OSError, ValueError):
            # a damaged settings file must not take the whole site down
            logger.warning("settings.json is unreadable, using defaults")
    return settings


def save_settings(changes):
    settings = load_settings()
    settings.update(changes)
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(settings, indent=2))
    return settings


def safe_error(error):
    """Error text that is safe to show in the browser: no server file paths."""
    text = str(error)
    for root in {str(BASE_DIR), str(DATA_DIR)}:
        text = text.replace(root, "<app>")
    return text[:300]


def model_path(settings):
    return YOLO_DIR / Path(settings["model_file"]).name
