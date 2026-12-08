import uuid

import cv2

import config
from detection.detector import get_detector
from vision.analyzer import SafetyAnalyzer
from vision.visualization import draw_detections


def process_image(path, settings, zones, detector=None):
    frame = cv2.imread(str(path))
    if frame is None:
        raise ValueError("The image could not be read")
    detector = detector or get_detector(settings)
    height, width = frame.shape[:2]

    detections = detector.detect(frame, settings["confidence"])
    workers = [d for d in detections if d["label"] == "person"]
    # left to right numbering, there is nothing to track in a single image
    workers.sort(key=lambda d: d["box"][0])
    for number, worker in enumerate(workers, start=1):
        worker["track_id"] = number

    analyzer = SafetyAnalyzer(settings, zones, confirm_frames=1, frame_seconds=0)
    analyzer.process(workers, detections, width, height, time=0)

    annotated = draw_detections(frame, detections, zones)
    result_name = f"{uuid.uuid4().hex}.jpg"
    cv2.imwrite(str(config.RESULT_DIR / result_name), annotated)

    incidents = analyzer.final_incidents()
    for incident in incidents:
        name = f"{uuid.uuid4().hex}.jpg"
        cv2.imwrite(str(config.EVIDENCE_DIR / name), annotated)
        incident["evidence_name"] = name

    return {
        "result_name": result_name,
        "detections": [dict(d, frame_number=0) for d in detections],
        "workers": list(analyzer.workers.values()),
        "incidents": incidents,
        "frames_processed": 1,
        "duration_seconds": 0,
    }
