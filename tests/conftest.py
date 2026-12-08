import os
import sys
import tempfile
from pathlib import Path

# tests must never touch the real database or uploads
os.environ["SAFETY_DATA_DIR"] = tempfile.mkdtemp(prefix="safety_tests_")
os.environ["OPENAI_API_KEY"] = ""
os.environ["SAFETY_SKIP_STARTUP"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np
import pytest

import config
from database import db


class FakeBoxes:
    def __init__(self, rows):
        self.data = np.array(rows, dtype=np.float32).reshape(-1, 6)

    def __len__(self):
        return len(self.data)

    def __getitem__(self, mask):
        return FakeBoxes(self.data[np.asarray(mask, dtype=bool)])

    @property
    def xyxy(self):
        return self.data[:, :4]

    @property
    def xywh(self):
        x1, y1, x2, y2 = self.xyxy.T
        return np.stack([(x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1], axis=1)

    @property
    def conf(self):
        return self.data[:, 4]

    @property
    def cls(self):
        return self.data[:, 5]


class FakeDetector:
    """Fixed boxes instead of a neural network, so rules can be tested exactly."""
    labels = {0: "person", 1: "no_helmet", 2: "vest", 3: "machinery"}

    def __init__(self, rows):
        self.rows = rows

    def raw_boxes(self, frame, confidence=0.1):
        return FakeBoxes(self.rows)

    def to_detections(self, boxes, min_confidence):
        from detection.detector import Detector
        return Detector.to_detections(self, boxes, min_confidence)

    def detect(self, frame, min_confidence=0.35):
        return self.to_detections(self.raw_boxes(frame), min_confidence)


# one worker without a helmet but wearing a vest
WORKER_ROWS = [[100, 80, 200, 380, 0.9, 0],
               [130, 85, 170, 125, 0.8, 1],
               [110, 160, 190, 260, 0.7, 2]]


@pytest.fixture(autouse=True)
def clean_database():
    config.DATABASE_PATH.unlink(missing_ok=True)
    db.init_db()


@pytest.fixture
def settings():
    return dict(config.DEFAULT_SETTINGS)


@pytest.fixture
def image_file(tmp_path):
    path = tmp_path / "site.jpg"
    cv2.imwrite(str(path), np.full((480, 640, 3), 120, np.uint8))
    return path


@pytest.fixture
def video_file(tmp_path):
    path = tmp_path / "site.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (640, 480))
    for _ in range(30):
        writer.write(np.full((480, 640, 3), 120, np.uint8))
    writer.release()
    return path


@pytest.fixture
def video_id():
    return db.insert("videos", {"media_type": "video", "original_name": "a.mp4",
                                "stored_name": "a.mp4"})


def sample_incident(video_id, **changes):
    incident = {"video_id": video_id, "track_id": 1, "violation_type": "no_helmet",
                "confidence": 0.9, "occurrences": 3, "zone_seconds": 8,
                "near_machinery": 1, "history_count": 2, "ppe_compliant": 0}
    incident.update(changes)
    return incident
