import logging
from functools import lru_cache
from pathlib import Path

import config  # keep before ultralytics: sets server-safe environment defaults
from ultralytics import YOLO

logger = logging.getLogger("detector")

# Different datasets spell the same class differently.
CLASS_ALIASES = {
    "person": "person",
    "helmet": "helmet",
    "hardhat": "helmet",
    "nohelmet": "no_helmet",
    "nohardhat": "no_helmet",
    "vest": "vest",
    "safetyvest": "vest",
    "novest": "no_vest",
    "nosafetyvest": "no_vest",
    "gloves": "gloves",
    "nogloves": "no_gloves",
    "boots": "boots",
    "noboots": "no_boots",
    "goggles": "goggles",
    "nogoggle": "no_goggles",
    "nogoggles": "no_goggles",
    "mask": "mask",
    "nomask": "no_mask",
    "forklift": "machinery",
    "machinery": "machinery",
    "vehicle": "machinery",
    "truck": "machinery",
}

# Low-confidence person boxes are still useful to ByteTrack.
TRACKING_FLOOR = 0.1


def standard_label(name):
    key = "".join(ch for ch in name.lower() if ch.isalnum())
    return CLASS_ALIASES.get(key, name.lower())


class Detector:
    def __init__(self, weights, device="cpu", image_size=640):
        weights = Path(weights)
        # Ultralytics can download its own pretrained files, but not ours.
        if not weights.exists() and not weights.name.startswith("yolo"):
            raise FileNotFoundError(f"Model weights not found: {weights}")
        self.model = YOLO(str(weights))
        if device != "cpu":
            import torch
            if not torch.cuda.is_available():
                # e.g. Render has no GPU, so never fail because Settings says "0"
                logger.warning("device=%s requested but no GPU is available, using cpu", device)
                device = "cpu"
        self.device = device
        self.image_size = image_size
        self.labels = {i: standard_label(n) for i, n in self.model.names.items()}

    def supported_labels(self):
        return sorted(set(self.labels.values()))

    def raw_boxes(self, frame, confidence=TRACKING_FLOOR):
        result = self.model.predict(frame, conf=confidence, imgsz=self.image_size,
                                    device=self.device, verbose=False)[0]
        return result.boxes.cpu().numpy()

    def to_detections(self, boxes, min_confidence):
        detections = []
        for box, score, class_id in zip(boxes.xyxy, boxes.conf, boxes.cls):
            if score < min_confidence:
                continue
            detections.append({
                "label": self.labels[int(class_id)],
                "confidence": round(float(score), 3),
                "box": [float(v) for v in box],
                "track_id": None,
            })
        return detections

    def detect(self, frame, min_confidence=0.35):
        return self.to_detections(self.raw_boxes(frame, min_confidence), min_confidence)


@lru_cache(maxsize=2)
def _cached_detector(path, modified, device, image_size):
    return Detector(path, device, image_size)


def get_detector(settings=None):
    settings = settings or config.load_settings()
    path = config.model_path(settings)
    modified = path.stat().st_mtime if path.exists() else 0
    return _cached_detector(str(path), modified, settings["device"], settings["image_size"])
