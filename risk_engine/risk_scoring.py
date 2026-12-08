"""Transparent rule-based risk score (0 to 100).

score = (type weight + repeats + zone time + machinery + history + other PPE)
        x (0.7 + 0.3 x detection confidence)
"""

TYPE_WEIGHTS = {
    "no_helmet": 45,
    "machinery_proximity": 45,
    "restricted_zone": 40,
    "no_vest": 25,
}


def category_for(score):
    if score >= 75:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 25:
        return "Medium"
    return "Low"


def score_factors(features):
    """List of (reason, points) that make up the score."""
    kind = features["violation_type"]
    factors = [(f"{kind.replace('_', ' ')} violation", TYPE_WEIGHTS[kind])]

    repeats = max(features["occurrences"] - 1, 0)
    if repeats:
        factors.append((f"repeated {repeats} time(s)", min(repeats * 8, 24)))
    if features["zone_seconds"] > 0:
        points = min(round(features["zone_seconds"] * 2), 20)
        factors.append((f"{features['zone_seconds']:.1f} s inside a restricted zone", points))
    if features["near_machinery"] and kind != "machinery_proximity":
        factors.append(("close to machinery in the image", 20))
    if features["history_count"]:
        factors.append((f"{features['history_count']} other violation(s) by this worker",
                        min(features["history_count"] * 8, 24)))
    if not features["ppe_compliant"] and kind in ("restricted_zone", "machinery_proximity"):
        factors.append(("required PPE also missing", 10))
    return factors


def rule_score(features):
    total = sum(points for _, points in score_factors(features))
    total *= 0.7 + 0.3 * features["confidence"]
    return int(round(min(max(total, 0), 100)))


def explain(features):
    parts = [f"{reason} (+{points})" for reason, points in score_factors(features)]
    return (f"{'; '.join(parts)}; scaled by detection confidence "
            f"{features['confidence']:.2f}. Rule score: {rule_score(features)}/100.")
