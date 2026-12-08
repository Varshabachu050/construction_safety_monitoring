"""Random Forest risk classifier.

There is no public labelled dataset of construction incident risk, so the
model is trained on SYNTHETIC records labelled by the rule score plus noise.
It demonstrates the ML workflow; it is not evidence about real site risk.

python -m risk_engine.risk_model
"""
import logging
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split

import config
from risk_engine.feature_engineering import FEATURE_COLUMNS, VIOLATION_TYPES, to_frame
from risk_engine.risk_scoring import category_for, explain, rule_score

logger = logging.getLogger("risk_model")

CATEGORY_MIDPOINTS = {"Low": 12, "Medium": 37, "High": 62, "Critical": 87}
SYNTHETIC_CSV = config.BASE_DIR / "data" / "processed" / "SYNTHETIC_risk_data.csv"


def make_synthetic_data(rows=4000, seed=42):
    random = np.random.default_rng(seed)
    records = []
    for _ in range(rows):
        kind = str(random.choice(VIOLATION_TYPES))
        in_zone = kind == "restricted_zone" or random.random() < 0.15
        record = {
            "violation_type": kind,
            "ppe_compliant": int(kind not in ("no_helmet", "no_vest") and random.random() < 0.6),
            "occurrences": int(min(random.geometric(0.6), 6)),
            "zone_seconds": round(float(random.exponential(6)), 1) if in_zone else 0.0,
            "near_machinery": int(kind == "machinery_proximity" or random.random() < 0.2),
            "history_count": int(min(random.poisson(0.7), 3)),
            "confidence": round(float(random.uniform(0.35, 0.99)), 2),
        }
        noisy = rule_score(record) + random.normal(0, 4)
        record["risk_category"] = category_for(noisy)
        records.append(record)
    return pd.DataFrame(records)


def train(rows=4000, save_path=None, csv_path=None):
    data = make_synthetic_data(rows)
    csv_path = csv_path or SYNTHETIC_CSV
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(csv_path, index=False)

    features = to_frame(data)
    labels = data["risk_category"]
    train_x, test_x, train_y, test_y = train_test_split(
        features, labels, test_size=0.25, random_state=42, stratify=labels)

    model = RandomForestClassifier(n_estimators=150, max_depth=12, random_state=42)
    model.fit(train_x, train_y)
    predicted = model.predict(test_x)

    metrics = {
        "data": "synthetic",
        "accuracy": round(float(accuracy_score(test_y, predicted)), 3),
        "report": classification_report(test_y, predicted, zero_division=0),
    }
    save_path = save_path or config.RISK_MODEL_PATH
    save_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "columns": FEATURE_COLUMNS, "metrics": metrics}, save_path)
    return metrics


@lru_cache(maxsize=4)
def _load_cached(path, modified):
    """Read the model file once per file version instead of once per incident."""
    try:
        saved = joblib.load(path)
    except Exception:
        # e.g. saved with a different scikit-learn version. Say so in the logs
        # instead of silently switching to rule-based scoring.
        logger.exception("Risk model %s could not be loaded; using rule-based scoring", path)
        return None
    if saved.get("columns") != FEATURE_COLUMNS:
        logger.error("Risk model %s has different feature columns; using rule-based scoring", path)
        return None
    return saved


def load_model(path=None):
    path = path or config.RISK_MODEL_PATH
    if not path.exists():
        return None
    return _load_cached(str(path), path.stat().st_mtime)


def assess(features, path=None):
    rules = rule_score(features)
    saved = load_model(path)
    if saved is None:
        score, method = rules, "rule-based"
    else:
        model = saved["model"]
        probabilities = model.predict_proba(to_frame([features]))[0]
        score = int(round(sum(CATEGORY_MIDPOINTS[name] * p
                              for name, p in zip(model.classes_, probabilities))))
        method = "random forest"
    explanation = explain(features)
    if saved is not None:
        explanation += f" Random Forest (trained on synthetic data) score: {score}/100."
    return {"score": score, "category": category_for(score), "rule_score": rules,
            "method": method, "explanation": explanation}


if __name__ == "__main__":
    result = train()
    print("Trained on SYNTHETIC data; accuracy only shows the model learned the rules.")
    print(f"Test accuracy: {result['accuracy']}")
    print(result["report"])
