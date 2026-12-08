import json
from datetime import datetime

from agents.common import failed, note
from database import db

NAME = "Incident Reporting Agent"

INCIDENT_COLUMNS = ["video_id", "worker_id", "track_id", "violation_type", "confidence",
                    "video_time", "occurrences", "zone_seconds", "near_machinery",
                    "zone_name", "evidence_name"]


def incident_reporting(state):
    incident, risk = state["incident"], state["risk"]
    advice = state["recommendation"]
    try:
        incident_id = db.insert(
            "incidents", {c: incident[c] for c in INCIDENT_COLUMNS if c in incident})
        db.insert("risk_assessments", {"incident_id": incident_id, **risk})
        db.insert("recommendations", {
            "incident_id": incident_id,
            "priority": advice["priority"],
            "summary": advice["summary"],
            "corrective_actions": json.dumps(advice["corrective_actions"]),
            "preventive_measures": json.dumps(advice["preventive_measures"]),
            "source": advice["source"],
        })
        report = {
            "incident_id": incident_id,
            "date_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "worker_track_id": incident["track_id"],
            "violation": incident["violation_name"],
            "confidence": incident["confidence"],
            "risk_score": risk["score"],
            "risk_category": risk["category"],
            "explanation": advice["summary"],
            "recommended_actions": advice["corrective_actions"],
        }
        db.insert("reports", {"incident_id": incident_id, "report_type": "incident",
                              "content": json.dumps(report)})
        return {"incident_id": incident_id, "report": report,
                "log": note(state, NAME, f"saved incident {incident_id}")}
    except Exception as error:
        return {"incident_id": None, **failed(state, NAME, error)}
