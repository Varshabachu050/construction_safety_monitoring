"""Runs an analysis job and saves everything it finds."""
import json
import logging
import queue
import threading
from datetime import datetime

import config
from agents.workflow import run_workflow
from database import db
from vision.image_processor import process_image
from vision.video_processor import process_video

logger = logging.getLogger("jobs")
jobs = queue.Queue()
worker_started = threading.Lock()


def active_zones():
    rows = db.query("SELECT name, points FROM restricted_zones WHERE is_active = 1")
    return [{"name": r["name"], "points": json.loads(r["points"])} for r in rows]


def save_results(video_id, result):
    worker_ids = {}
    for worker in result["workers"]:
        worker_ids[worker["track_id"]] = db.insert("workers", {"video_id": video_id, **worker})

    db.insert_many("detections", [{
        "video_id": video_id, "frame_number": d["frame_number"],
        "track_id": d.get("track_id"), "label": d["label"], "confidence": d["confidence"],
        "x1": d["box"][0], "y1": d["box"][1], "x2": d["box"][2], "y2": d["box"][3],
    } for d in result["detections"]])

    for incident in result["incidents"]:
        incident = {**incident, "video_id": video_id,
                    "worker_id": worker_ids.get(incident["track_id"])}
        state = run_workflow(incident)
        if state.get("errors"):
            logger.warning("Agent errors: %s", state["errors"])


def run_analysis(video_id):
    media = db.query_one("SELECT * FROM videos WHERE id = ?", (video_id,))
    if media is None:
        return
    try:
        settings = config.load_settings()
        zones = active_zones() if media["use_zones"] else []
        db.update("videos", video_id, {"status": "processing", "progress": 1,
                                       "model_file": settings["model_file"]})
        if media["media_type"] == "image":
            result = process_image(config.IMAGE_DIR / media["stored_name"], settings, zones)
        else:
            result = process_video(
                config.VIDEO_DIR / media["stored_name"], settings, zones,
                on_progress=lambda p: db.update("videos", video_id, {"progress": p}))
        save_results(video_id, result)
        db.update("videos", video_id, {
            "status": "completed", "progress": 100,
            "result_name": result["result_name"],
            "frames_processed": result["frames_processed"],
            "duration_seconds": result["duration_seconds"],
            "completed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })
    except Exception as error:
        logger.exception("Analysis %s failed", video_id)
        db.update("videos", video_id, {"status": "failed", "error": config.safe_error(error)})


def _work_forever():
    while True:
        run_analysis(jobs.get())
        jobs.task_done()


def queue_video(video_id):
    """Videos are processed one at a time on a background thread."""
    if worker_started.acquire(blocking=False):
        threading.Thread(target=_work_forever, daemon=True).start()
    jobs.put(video_id)


def fail_interrupted_jobs():
    for row in db.query("SELECT id FROM videos WHERE status IN ('queued', 'processing')"):
        db.update("videos", row["id"], {
            "status": "failed", "error": "The application stopped during analysis"})


def delete_media(video_id):
    media = db.query_one("SELECT * FROM videos WHERE id = ?", (video_id,))
    if media is None:
        return False
    folder = config.IMAGE_DIR if media["media_type"] == "image" else config.VIDEO_DIR
    files = [folder / media["stored_name"]]
    if media["result_name"]:
        files.append(config.RESULT_DIR / media["result_name"])
    for row in db.query("SELECT evidence_name FROM incidents WHERE video_id = ?", (video_id,)):
        if row["evidence_name"]:
            files.append(config.EVIDENCE_DIR / row["evidence_name"])
    for path in files:
        path.unlink(missing_ok=True)
    db.delete("videos", video_id)
    return True
