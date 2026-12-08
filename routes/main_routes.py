import json

from flask import Blueprint, abort, render_template, request, send_from_directory

import config
from agents.llm import get_llm
from database import db
from detection.detector import get_detector
from risk_engine.risk_model import load_model
from services import analytics_service

main = Blueprint("main", __name__)

MEDIA_FOLDERS = {"results": "RESULT_DIR", "evidence": "EVIDENCE_DIR"}


def media_list():
    return db.query("""SELECT v.*,
        (SELECT COUNT(*) FROM workers w WHERE w.video_id = v.id) AS worker_count,
        (SELECT COUNT(*) FROM incidents i WHERE i.video_id = v.id) AS incident_count
        FROM videos v ORDER BY v.id DESC""")


@main.route("/")
def dashboard():
    return render_template("dashboard.html", stats=analytics_service.summary(),
                           recent=analytics_service.incident_list(limit=5))


@main.route("/upload/<media_type>")
def upload(media_type):
    if media_type not in ("image", "video"):
        abort(404)
    extensions = config.IMAGE_EXTENSIONS if media_type == "image" else config.VIDEO_EXTENSIONS
    return render_template("upload.html", media_type=media_type,
                           extensions=sorted(extensions), max_mb=config.MAX_UPLOAD_MB)


@main.route("/monitoring")
def monitoring():
    return render_template("monitoring.html", media=media_list())


@main.route("/monitoring/<int:video_id>")
def monitoring_detail(video_id):
    media = db.query_one("SELECT * FROM videos WHERE id = ?", (video_id,))
    if media is None:
        abort(404)
    workers = db.query("SELECT * FROM workers WHERE video_id = ? ORDER BY track_id", (video_id,))
    incidents = analytics_service.incident_list({"video_id": video_id})
    return render_template("media_detail.html", media=media, workers=workers,
                           incidents=incidents)


@main.route("/results")
def results():
    video_id = request.args.get("video_id", type=int)
    page = max(request.args.get("page", 1, type=int), 1)
    where, params = ("WHERE d.video_id = ?", [video_id]) if video_id else ("", [])
    rows = db.query(f"""SELECT d.*, v.original_name FROM detections d
        JOIN videos v ON v.id = d.video_id {where}
        ORDER BY d.video_id DESC, d.frame_number, d.id LIMIT 101 OFFSET ?""",
                    [*params, (page - 1) * 100])
    counts = db.query(f"""SELECT label, COUNT(*) AS n, AVG(confidence) AS average
        FROM detections d {where} GROUP BY label ORDER BY n DESC""", params)
    return render_template("results.html", rows=rows[:100], counts=counts, page=page,
                           has_next=len(rows) > 100, media=media_list(), video_id=video_id)


@main.route("/workers")
def workers():
    rows = db.query("""SELECT w.*, v.original_name, v.media_type,
        (SELECT COUNT(*) FROM incidents i WHERE i.worker_id = w.id) AS incident_count
        FROM workers w JOIN videos v ON v.id = w.video_id
        ORDER BY w.video_id DESC, w.track_id""")
    return render_template("workers.html", workers=rows)


@main.route("/incidents")
def incidents():
    filters = {k: request.args.get(k, "") for k in ("category", "violation_type", "status")}
    return render_template("incidents.html", filters=filters,
                           incidents=analytics_service.incident_list(filters),
                           categories=analytics_service.CATEGORIES)


@main.route("/incidents/<int:incident_id>")
def incident_detail(incident_id):
    found = analytics_service.incident_list({"id": incident_id})
    if not found:
        abort(404)
    item = found[0]
    return render_template(
        "incident_detail.html", item=item,
        corrective=json.loads(item["corrective_actions"] or "[]"),
        preventive=json.loads(item["preventive_measures"] or "[]"))


@main.route("/analytics")
def analytics():
    model = load_model()
    return render_template("analytics.html", stats=analytics_service.summary(),
                           model_metrics=model["metrics"] if model else None)


@main.route("/recommendations")
def recommendations():
    items = analytics_service.incident_list({"status": "open"}, limit=100)
    for item in items:
        item["actions"] = json.loads(item["corrective_actions"] or "[]")
        item["measures"] = json.loads(item["preventive_measures"] or "[]")
    return render_template("recommendations.html", items=items)


@main.route("/notifications")
def notifications():
    rows = db.query("""SELECT * FROM notifications
        ORDER BY is_read, CASE level WHEN 'critical' THEN 0 ELSE 1 END, id DESC""")
    return render_template("notifications.html", notifications=rows)


@main.route("/reports")
def reports_page():
    files = db.query("SELECT * FROM reports WHERE file_name IS NOT NULL ORDER BY id DESC")
    return render_template("reports.html", files=files,
                           categories=analytics_service.CATEGORIES,
                           media=media_list())


@main.route("/settings")
def settings():
    current = config.load_settings()
    models = sorted(p.name for p in config.YOLO_DIR.glob("*.pt"))
    labels, model_error = [], None
    try:
        labels = get_detector(current).supported_labels()
    except Exception as error:
        model_error = config.safe_error(error)
    return render_template("settings.html", settings=current, models=models,
                           labels=labels, model_error=model_error,
                           llm_ready=get_llm() is not None, media=media_list())


@main.route("/media/<kind>/<name>")
def media_file(kind, name):
    if kind not in MEDIA_FOLDERS:
        abort(404)
    return send_from_directory(getattr(config, MEDIA_FOLDERS[kind]), name, conditional=True)
