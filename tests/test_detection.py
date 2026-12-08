import numpy as np
import pytest

import config
from conftest import WORKER_ROWS, FakeDetector
from detection.detector import Detector, standard_label
from vision.analyzer import SafetyAnalyzer
from vision.image_processor import process_image
from vision.safety_checks import match_ppe, ppe_status
from vision.video_processor import process_video, video_info
from vision.zone_detector import near_machinery, validate_points, zone_containing

PERSON = {"label": "person", "track_id": 1, "confidence": 0.9, "box": [100, 80, 200, 380]}


def test_pretrained_model_loads_and_runs():
    detector = Detector(config.YOLO_DIR / "yolo11n.pt")
    assert "person" in detector.supported_labels()
    assert detector.detect(np.zeros((320, 320, 3), np.uint8)) == []


@pytest.mark.skipif(not (config.YOLO_DIR / "ppe_best.pt").exists(), reason="PPE model not trained")
def test_ppe_model_has_ppe_classes():
    labels = Detector(config.YOLO_DIR / "ppe_best.pt").supported_labels()
    assert {"person", "helmet", "no_helmet", "vest", "no_vest"} <= set(labels)


def test_missing_weights_raise(tmp_path):
    with pytest.raises(FileNotFoundError):
        Detector(tmp_path / "custom.pt")


def test_class_names_from_both_datasets():
    assert standard_label("NO-Hardhat") == "no_helmet"
    assert standard_label("Safety Vest") == "vest"
    assert standard_label("Person") == "person"


def test_nothing_detected_means_unknown_not_missing():
    assert ppe_status([], "helmet", "no_helmet", 0.45)[0] == "unknown"


def test_weak_missing_detection_is_ignored():
    weak = [{"label": "no_helmet", "confidence": 0.4}]
    assert ppe_status(weak, "helmet", "no_helmet", 0.45)[0] == "unknown"


def test_ppe_is_matched_to_the_right_worker():
    other = dict(PERSON, box=[400, 80, 500, 380])
    helmet = {"label": "no_helmet", "confidence": 0.8, "box": [430, 90, 470, 120]}
    assert match_ppe([PERSON, other], [helmet]) == [[], [helmet]]


def test_zone_uses_the_feet():
    zone = {"name": "pit", "points": [[0, 0.7], [0.5, 0.7], [0.5, 1], [0, 1]]}
    assert zone_containing(PERSON["box"], [zone], 640, 480) == "pit"
    assert zone_containing([100, 10, 200, 200], [zone], 640, 480) is None


def test_zone_validation():
    with pytest.raises(ValueError):
        validate_points([[0, 0], [1, 1]])
    with pytest.raises(ValueError):
        validate_points([[0, 0], [2, 0], [1, 1]])


def test_machinery_proximity():
    assert near_machinery(PERSON["box"], [[220, 100, 400, 380]], 0.5)
    assert not near_machinery(PERSON["box"], [[600, 100, 700, 380]], 0.5)


def test_violation_needs_several_frames_and_counts_repeats(settings):
    analyzer = SafetyAnalyzer(settings, [], confirm_frames=4, frame_seconds=1)
    bare = {"label": "no_helmet", "confidence": 0.8, "box": [130, 85, 170, 125]}
    helmet = dict(bare, label="helmet")
    confirmed = []
    # without helmet, then wearing it for a while, then without again
    for time, item in enumerate([bare] * 6 + [helmet] * 10 + [bare] * 6):
        confirmed += analyzer.process([dict(PERSON)], [item], 640, 480, time)
    assert len(confirmed) == 1
    [incident] = analyzer.final_incidents()
    assert incident["violation_type"] == "no_helmet"
    assert incident["occurrences"] == 2


def test_single_frame_flicker_is_not_an_incident(settings):
    analyzer = SafetyAnalyzer(settings, [], confirm_frames=4, frame_seconds=1)
    bare = {"label": "no_helmet", "confidence": 0.8, "box": [130, 85, 170, 125]}
    analyzer.process([dict(PERSON)], [bare], 640, 480, 0)
    assert analyzer.final_incidents() == []


def test_image_processing(settings, image_file):
    result = process_image(image_file, settings, [], FakeDetector(WORKER_ROWS))
    assert len(result["workers"]) == 1
    assert [i["violation_type"] for i in result["incidents"]] == ["no_helmet"]
    assert (config.RESULT_DIR / result["result_name"]).exists()


def test_video_processing(settings, video_file):
    progress = []
    result = process_video(video_file, settings, [], progress.append, FakeDetector(WORKER_ROWS))
    assert result["frames_processed"] == 15
    assert len(result["workers"]) == 1
    assert len(result["incidents"]) == 1
    assert progress
    assert video_info(config.RESULT_DIR / result["result_name"])["readable"]
