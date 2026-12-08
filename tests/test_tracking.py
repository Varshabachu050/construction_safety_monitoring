from conftest import FakeBoxes
from tracking.tracker import WorkerTracker

LABELS = {0: "person", 1: "helmet"}


def test_ids_stay_with_moving_workers_and_ignore_ppe():
    tracker = WorkerTracker(frame_rate=10)
    seen = []
    for step in range(10):
        shift = step * 4
        boxes = FakeBoxes([[50 + shift, 50, 120 + shift, 300, 0.9, 0],
                           [400 - shift, 60, 470 - shift, 310, 0.85, 0],
                           [60 + shift, 50, 100 + shift, 80, 0.9, 1]])
        seen.append({w["track_id"] for w in tracker.update(boxes, LABELS)})
    assert len(seen[-1]) == 2
    assert all(ids == seen[-1] for ids in seen[1:])


def test_empty_frame():
    assert WorkerTracker().update(FakeBoxes([]), LABELS) == []
