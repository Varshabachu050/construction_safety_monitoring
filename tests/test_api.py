import io

import pytest

import config
from agents.workflow import run_workflow
from app import create_app
from conftest import WORKER_ROWS, FakeDetector, sample_incident
from database import db
from services import incident_service, report_service
from vision import image_processor

PAGES = ["/", "/upload/video", "/upload/image", "/monitoring", "/results", "/workers",
         "/incidents", "/analytics", "/recommendations", "/notifications", "/reports", "/settings"]


@pytest.fixture
def client():
    return create_app().test_client()


@pytest.mark.parametrize("page", PAGES)
def test_pages_load_empty_and_with_data(client, video_id, page):
    assert client.get(page).status_code == 200
    db.insert("workers", {"video_id": video_id, "track_id": 1, "helmet_missing": 2})
    run_workflow(sample_incident(video_id))
    assert client.get(page).status_code == 200


def test_health_and_empty_stats(client):
    assert client.get("/api/health").get_json()["status"] == "ok"
    stats = client.get("/api/stats").get_json()
    assert stats["incidents"] == 0 and stats["compliance"] is None


def test_upload_rejects_bad_files(client):
    for name, content in [("a.exe", b"x"), ("a.jpg", b"not an image")]:
        reply = client.post("/api/upload/image", data={"file": (io.BytesIO(content), name)})
        assert reply.status_code == 400
    assert client.post("/api/upload/video", data={}).status_code == 400


def test_upload_to_dashboard_flow(client, image_file, monkeypatch):
    queued = []
    monkeypatch.setattr(incident_service, "queue_video", queued.append)
    monkeypatch.setattr(image_processor, "get_detector", lambda s: FakeDetector(WORKER_ROWS))
    reply = client.post("/api/upload/image",
                        data={"file": (io.BytesIO(image_file.read_bytes()), "site.jpg")})
    assert reply.status_code == 202
    incident_service.run_analysis(queued[0])

    assert client.get(f"/api/videos/{queued[0]}").get_json()["status"] == "completed"
    stats = client.get("/api/stats").get_json()
    assert stats["helmet_violations"] == 1 and stats["workers"] == 1
    assert stats["compliance"] == 50.0
    [incident] = client.get("/api/incidents").get_json()
    assert client.get(f"/incidents/{incident['id']}").status_code == 200
    assert client.get(f"/media/evidence/{incident['evidence_name']}").status_code == 200
    assert client.delete(f"/api/videos/{queued[0]}").status_code == 200
    assert client.get("/api/stats").get_json()["incidents"] == 0


def test_zones_and_settings(client):
    bad = client.post("/api/zones", json={"name": "x", "points": [[0, 0]]})
    assert bad.status_code == 400
    good = client.post("/api/zones", json={"name": "pit", "points": [[0, 0], [1, 0], [1, 1]]})
    assert good.status_code == 201
    zone_id = good.get_json()["id"]
    client.patch(f"/api/zones/{zone_id}", json={"is_active": False})
    assert incident_service.active_zones() == []
    assert client.delete(f"/api/zones/{zone_id}").status_code == 200
    assert client.post("/api/settings", json={"confidence": 5}).status_code == 400
    assert client.post("/api/settings", json={"model_file": "../x.pt"}).status_code == 400
    assert client.post("/api/settings", json={"confidence": 0.4}).get_json()["confidence"] == 0.4


def test_other_origin_is_blocked(client):
    reply = client.post("/api/zones", json={}, headers={"Origin": "http://evil.example"})
    assert reply.status_code == 403


def test_reports(client, video_id):
    run_workflow(sample_incident(video_id))
    pdf = client.post("/reports/create", data={"format": "pdf"})
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")
    csv_reply = client.post("/reports/create", data={"format": "csv"})
    assert "Missing helmet" in csv_reply.data.decode("utf-8-sig")
    assert db.query_one("SELECT COUNT(*) AS n FROM reports WHERE file_name IS NOT NULL")["n"] == 2
    assert report_service._safe_cell("=1+1") == "'=1+1"
    assert (config.REPORT_DIR).exists()
