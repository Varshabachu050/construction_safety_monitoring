from ultralytics.trackers.byte_tracker import BYTETracker
from ultralytics.utils import YAML, IterableSimpleNamespace
from ultralytics.utils.checks import check_yaml


class WorkerTracker:
    """ByteTrack applied to person boxes only, one instance per video."""

    def __init__(self, frame_rate=30):
        options = IterableSimpleNamespace(**YAML.load(check_yaml("bytetrack.yaml")))
        self.tracker = BYTETracker(args=options)
        self.tracker.max_frames_lost = max(int(frame_rate * 1.5), 10)
        self.tracker.reset_id()

    def update(self, boxes, labels):
        """boxes: all YOLO boxes of a frame (numpy). Returns tracked workers."""
        is_person = [labels[int(c)] == "person" for c in boxes.cls]
        persons = boxes[is_person] if len(boxes) else boxes
        tracks = self.tracker.update(persons)

        workers = []
        for row in tracks:
            x1, y1, x2, y2, track_id, score = row[:6]
            workers.append({
                "label": "person",
                "track_id": int(track_id),
                "confidence": round(float(score), 3),
                "box": [float(x1), float(y1), float(x2), float(y2)],
            })
        return workers
