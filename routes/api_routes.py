import json
import os

import cv2
from flask import Blueprint, Response, abort, jsonify, request

import config
from database import db
from services import analytics_service, incident_service
from services.upload_service import save_upload
from vision.video_processor import video_info
from vision.zone_detector import validate_points

api = Blueprint("api", __name__)

# setting name -> (type, smallest, largest)
NUMBER_SETTINGS = {
    "confidence": (float, 0.1, 0.95),
    "violation_confidence": (float, 0.1, 0.95),
    "frame_stride": (int, 1, 10),
    "confirm_frames": (int, 1, 10),
    "image_size": (int, 320, 1280),
    "repeat_gap_seconds": (float, 0.5, 60),
    "proximity_ratio": (float, 0.0, 5.0),
}


def find(table, row_id):
    row = db.query_one(f"SELECT * FROM {table} WHERE id = ?", (row_id,))
    if row is None:
        abort(404)
    return row


@api.route("/health")
def health():
    """Used by Render's health check. Cheap: it does not run any AI model."""
    settings = config.load_settings()
    db.query("SELECT 1")
    writable = os.access(config.UPLOAD_DIR, os.W_OK) and os.access(config.DATABASE_PATH.parent, os.W_OK)
    return jsonify(status="ok", database="ok", storage="ok" if writable else "read-only",
                   model=settings["model_file"],
                   model_found=config.model_path(settings).exists(),
                   risk_model=config.RISK_MODEL_PATH.exists())


@api.route("/stats")
def stats():
    return jsonify(analytics_service.summary())


@api.route("/charts")
def charts():
    return jsonify(analytics_service.charts())


@api.route("/upload/<media_type>", methods=["POST"])
def upload(media_type):
    if media_type not in ("image", "video"):
        abort(404)
    try:
        video_id = save_upload(request.files.get("file"), media_type,
                               request.form.get("use_zones") == "1")
    except ValueError as error:
        return jsonify(error=str(error)), 400
    incident_service.queue_video(video_id)
    return jsonify(id=video_id, status="queued"), 202


@api.route("/videos")
def videos():
    return jsonify(db.query("SELECT * FROM videos ORDER BY id DESC"))


@api.route("/videos/<int:video_id>")
def video_status(video_id):
    return jsonify(find("videos", video_id))


@api.route("/videos/<int:video_id>", methods=["DELETE"])
def delete_video(video_id):
    if find("videos", video_id)["status"] in ("queued", "processing"):
        return jsonify(error="Wait until the analysis has finished"), 409
    incident_service.delete_media(video_id)
    return jsonify(deleted=video_id)


@api.route("/videos/<int:video_id>/detections")
def video_detections(video_id):
    find("videos", video_id)
    return jsonify(db.query("SELECT * FROM detections WHERE video_id = ? "
                            "ORDER BY frame_number, id LIMIT 5000", (video_id,)))


@api.route("/videos/<int:video_id>/frame")
def first_frame(video_id):
    media = find("videos", video_id)
    if media["media_type"] == "image":
        frame = cv2.imread(str(config.IMAGE_DIR / media["stored_name"]))
    else:
        frame = video_info(config.VIDEO_DIR / media["stored_name"])["first_frame"]
    if frame is None:
        abort(404)
    return Response(cv2.imencode(".jpg", frame)[1].tobytes(), mimetype="image/jpeg")


@api.route("/workers")
def workers():
    return jsonify(db.query("SELECT * FROM workers ORDER BY video_id DESC, track_id"))


@api.route("/incidents")
def incidents():
    return jsonify(analytics_service.incident_list(request.args))


@api.route("/incidents/<int:incident_id>", methods=["PATCH"])
def update_incident(incident_id):
    find("incidents", incident_id)
    status = (request.get_json(silent=True) or {}).get("status")
    if status not in ("open", "resolved", "false_alarm"):
        return jsonify(error="Unknown status"), 400
    db.update("incidents", incident_id, {"status": status})
    return jsonify(id=incident_id, status=status)


@api.route("/incidents/<int:incident_id>", methods=["DELETE"])
def delete_incident(incident_id):
    item = find("incidents", incident_id)
    if item["evidence_name"]:
        shared = db.query_one("SELECT COUNT(*) AS n FROM incidents WHERE evidence_name = ?",
                              (item["evidence_name"],))["n"]
        if shared == 1:
            (config.EVIDENCE_DIR / item["evidence_name"]).unlink(missing_ok=True)
    db.delete("incidents", incident_id)
    return jsonify(deleted=incident_id)


@api.route("/recommendations")
def recommendations():
    return jsonify(db.query("SELECT * FROM recommendations ORDER BY id DESC"))


@api.route("/notifications")
def notifications():
    return jsonify(db.query("SELECT * FROM notifications ORDER BY id DESC"))


@api.route("/notifications/<int:notification_id>/read", methods=["POST"])
def read_notification(notification_id):
    find("notifications", notification_id)
    db.update("notifications", notification_id, {"is_read": 1})
    return jsonify(id=notification_id)


@api.route("/zones")
def zones():
    rows = db.query("SELECT * FROM restricted_zones ORDER BY id")
    for row in rows:
        row["points"] = json.loads(row["points"])
    return jsonify(rows)


@api.route("/zones", methods=["POST"])
def add_zone():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()[:50]
    if not name:
        return jsonify(error="Give the zone a name"), 400
    try:
        points = validate_points(data.get("points"))
    except ValueError as error:
        return jsonify(error=str(error)), 400
    zone_id = db.insert("restricted_zones", {"name": name, "points": json.dumps(points)})
    return jsonify(id=zone_id), 201


@api.route("/zones/<int:zone_id>", methods=["PATCH"])
def toggle_zone(zone_id):
    find("restricted_zones", zone_id)
    active = bool((request.get_json(silent=True) or {}).get("is_active"))
    db.update("restricted_zones", zone_id, {"is_active": int(active)})
    return jsonify(id=zone_id, is_active=active)


@api.route("/zones/<int:zone_id>", methods=["DELETE"])
def delete_zone(zone_id):
    find("restricted_zones", zone_id)
    db.delete("restricted_zones", zone_id)
    return jsonify(deleted=zone_id)


@api.route("/settings")
def get_settings():
    return jsonify(config.load_settings())


@api.route("/settings", methods=["POST"])
def update_settings():
    data = request.get_json(silent=True) or {}
    changes = {}
    for name, (kind, low, high) in NUMBER_SETTINGS.items():
        if name in data:
            try:
                value = kind(data[name])
            except (TypeError, ValueError):
                return jsonify(error=f"{name} must be a number"), 400
            if not low <= value <= high:
                return jsonify(error=f"{name} must be between {low} and {high}"), 400
            changes[name] = value
    if "model_file" in data:
        # only files already in models/yolo, loading unknown weights is unsafe
        if data["model_file"] not in [p.name for p in config.YOLO_DIR.glob("*.pt")]:
            return jsonify(error="Model file not found in models/yolo"), 400
        changes["model_file"] = data["model_file"]
    if "device" in data:
        if data["device"] not in ("cpu", "0"):
            return jsonify(error="Device must be cpu or 0 (first GPU)"), 400
        changes["device"] = data["device"]
    return jsonify(config.save_settings(changes))
