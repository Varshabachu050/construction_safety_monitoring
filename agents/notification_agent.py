from agents.common import failed, note
from database import db

NAME = "Supervisor Notification Agent"


def supervisor_notification(state):
    incident, risk = state["incident"], state["risk"]
    try:
        level = "critical" if risk["category"] == "Critical" else "high"
        message = (f"{risk['category']} risk: {incident['violation_name']}, worker "
                   f"{incident['track_id']} (score {risk['score']}). "
                   f"Priority: {state['recommendation']['priority']}.")
        db.insert("notifications", {"incident_id": state["incident_id"],
                                    "level": level, "message": message})
        return {"notification": {"level": level, "message": message},
                "log": note(state, NAME, f"{level} alert stored")}
    except Exception as error:
        return failed(state, NAME, error)
