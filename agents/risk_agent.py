from agents.common import failed, note
from risk_engine.feature_engineering import extract_features
from risk_engine.risk_model import assess
from risk_engine.risk_scoring import category_for, explain, rule_score

NAME = "Risk Assessment Agent"


def risk_assessment(state):
    features = extract_features(state["incident"])
    try:
        risk = assess(features)
        return {"risk": risk,
                "log": note(state, NAME, f"{risk['category']} ({risk['score']}) "
                                         f"by {risk['method']}")}
    except Exception as error:
        # keep the incident even if the model breaks
        score = rule_score(features)
        update = failed(state, NAME, error)
        update["risk"] = {"score": score, "category": category_for(score),
                          "rule_score": score, "method": "rule-based",
                          "explanation": explain(features)}
        return update
