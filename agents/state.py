from typing import Optional, TypedDict


class SafetyState(TypedDict, total=False):
    incident: dict          # input from the vision pipeline
    valid: bool
    risk: dict
    recommendation: dict
    report: dict
    incident_id: Optional[int]
    notification: Optional[dict]
    errors: list
    log: list
