from conftest import sample_incident
from risk_engine.feature_engineering import FEATURE_COLUMNS, extract_features, to_frame
from risk_engine.risk_model import assess, load_model, train
from risk_engine.risk_scoring import category_for, rule_score


def features(**changes):
    return extract_features(sample_incident(1, **changes))


def test_category_boundaries():
    assert [category_for(s) for s in (0, 24, 25, 49, 50, 74, 75, 100)] == [
        "Low", "Low", "Medium", "Medium", "High", "High", "Critical", "Critical"]


def test_score_range_and_order():
    mild = features(violation_type="no_vest", occurrences=1, zone_seconds=0,
                    near_machinery=0, history_count=0, confidence=0.5)
    severe = features()
    assert 0 <= rule_score(mild) < rule_score(severe) <= 100


def test_feature_columns():
    assert list(to_frame([features()]).columns) == FEATURE_COLUMNS


def test_fallback_without_model(tmp_path):
    result = assess(features(), path=tmp_path / "none.joblib")
    assert result["method"] == "rule-based"
    assert result["score"] == result["rule_score"]


def test_random_forest_train_save_predict(tmp_path):
    path = tmp_path / "model.joblib"
    metrics = train(rows=1000, save_path=path, csv_path=tmp_path / "synthetic.csv")
    assert metrics["data"] == "synthetic" and metrics["accuracy"] > 0.7
    assert load_model(path) is not None
    result = assess(features(), path=path)
    assert result["method"] == "random forest"
    assert result["category"] == category_for(result["score"])
