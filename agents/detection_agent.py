from agents.common import VIOLATION_NAMES, failed, note

NAME = "Detection Analysis Agent"
REQUIRED = ["video_id", "track_id", "violation_type", "confidence"]


def detection_analysis(state):
    try:
        incident = dict(state["incident"])
        missing = [f for f in REQUIRED if incident.get(f) is None]
        problem = None
        if missing:
            problem = f"missing fields {missing}"
        elif incident["violation_type"] not in VIOLATION_NAMES:
            problem = f"unknown violation type {incident['violation_type']}"
        elif not 0 < float(incident["confidence"]) <= 1:
            problem = "confidence out of range"

        if problem:
            return {"valid": False, "errors": [f"{NAME}: {problem}"],
                    "log": note(state, NAME, f"rejected, {problem}")}

        incident["violation_name"] = VIOLATION_NAMES[incident["violation_type"]]
        return {"incident": incident, "valid": True,
                "log": note(state, NAME, f"accepted {incident['violation_name']} "
                                         f"for worker {incident['track_id']}")}
    except Exception as error:
        return {"valid": False, **failed(state, NAME, error)}
