import pandas as pd

from risk_engine.risk_scoring import TYPE_WEIGHTS

VIOLATION_TYPES = sorted(TYPE_WEIGHTS)
NUMERIC_FEATURES = ["ppe_compliant", "occurrences", "zone_seconds",
                    "near_machinery", "history_count", "confidence"]
FEATURE_COLUMNS = NUMERIC_FEATURES + [f"type_{t}" for t in VIOLATION_TYPES]


def extract_features(incident):
    return {
        "violation_type": incident["violation_type"],
        "ppe_compliant": int(incident.get("ppe_compliant", 0)),
        "occurrences": int(incident.get("occurrences", 1)),
        "zone_seconds": float(incident.get("zone_seconds", 0)),
        "near_machinery": int(incident.get("near_machinery", 0)),
        "history_count": int(incident.get("history_count", 0)),
        "confidence": float(incident["confidence"]),
    }


def to_frame(records):
    """Numeric table with one-hot columns for the violation type."""
    data = pd.DataFrame(records)
    for kind in VIOLATION_TYPES:
        data[f"type_{kind}"] = (data["violation_type"] == kind).astype(int)
    return data[FEATURE_COLUMNS].fillna(0)
