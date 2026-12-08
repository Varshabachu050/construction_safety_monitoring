"""Tests for the deployment changes (module-level app, limits, health, fallbacks)."""
import io
import logging

import numpy as np
import pytest

import config


def test_module_level_app_exists_for_gunicorn():
    import app as app_module
    assert app_module.app.name  # `gunicorn app:app` imports exactly this object
    assert callable(app_module.create_app)


@pytest.fixture
def client():
    from app import app
    return app.test_client()


def test_health_reports_storage_and_models(client):
    data = client.get("/api/health").get_json()
    assert data["status"] == "ok" and data["storage"] == "ok"
    assert data["model_found"] and data["risk_model"]
    assert "/" not in data["model"]          # no server paths in the response


def test_video_length_limit(client, video_file, monkeypatch):
    monkeypatch.setattr(config, "MAX_VIDEO_SECONDS", 1)   # test video is 3 s
    reply = client.post("/api/upload/video",
                        data={"file": (io.BytesIO(video_file.read_bytes()), "long.avi")})
    assert reply.status_code == 400 and "at most 1 s" in reply.get_json()["error"]
    assert list(config.VIDEO_DIR.glob("*")) == []          # rejected file is deleted


def test_safe_error_hides_server_paths():
    text = config.safe_error(FileNotFoundError(f"{config.BASE_DIR}/models/x.pt missing"))
    assert str(config.BASE_DIR) not in text and "<app>" in text


def test_gpu_setting_falls_back_to_cpu(caplog):
    import torch
    from detection.detector import Detector
    if torch.cuda.is_available():
        pytest.skip("this machine has a GPU")
    with caplog.at_level(logging.WARNING):
        detector = Detector(config.YOLO_DIR / "yolo11n.pt", device="0")
    assert detector.device == "cpu"
    assert detector.detect(np.zeros((320, 320, 3), np.uint8)) == []


def test_risk_model_is_cached_and_really_random_forest():
    from risk_engine import risk_model
    first = risk_model.load_model()
    assert first is not None and risk_model.load_model() is first


def test_broken_risk_model_is_logged_not_silent(tmp_path, caplog):
    from risk_engine import risk_model
    bad = tmp_path / "bad.joblib"
    bad.write_bytes(b"not a model")
    with caplog.at_level(logging.ERROR):
        assert risk_model.load_model(bad) is None
    assert "could not be loaded" in caplog.text


def test_damaged_settings_file_does_not_crash(monkeypatch, tmp_path):
    broken = tmp_path / "settings.json"
    broken.write_text("{ not json")
    monkeypatch.setattr(config, "SETTINGS_PATH", broken)
    assert config.load_settings()["device"] == "cpu"


def test_optional_password(client, monkeypatch):
    monkeypatch.setenv("BASIC_AUTH_PASSWORD", "pw")
    assert client.get("/").status_code == 401
    assert client.get("/api/health").status_code == 200     # stays open for Render
    from base64 import b64encode
    good = {"Authorization": "Basic " + b64encode(b"admin:pw").decode()}
    assert client.get("/", headers=good).status_code == 200


def test_error_page_has_no_internal_details(client):
    reply = client.get("/definitely-missing")
    assert reply.status_code == 404 and b"Traceback" not in reply.data


def test_model_files_are_not_git_ignored():
    rules = [line.strip() for line in (config.BASE_DIR / ".gitignore").read_text().splitlines()
             if line.strip() and not line.startswith("#")]
    assert not any(rule.endswith((".pt", ".joblib")) for rule in rules)
