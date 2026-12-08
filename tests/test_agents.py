import json

from langchain_core.language_models.fake_chat_models import FakeListChatModel

from agents import recommendation_agent
from agents.workflow import run_workflow
from conftest import sample_incident
from database import db


def count(table):
    return db.query_one(f"SELECT COUNT(*) AS n FROM {table}")["n"]


def test_high_risk_runs_all_five_agents(video_id):
    state = run_workflow(sample_incident(video_id))
    assert state["risk"]["category"] in ("High", "Critical")
    assert len(state["log"]) == 5
    assert state["recommendation"]["source"] == "rule-based template"
    for table in ("incidents", "risk_assessments", "recommendations", "notifications", "reports"):
        assert count(table) == 1


def test_low_risk_skips_notification(video_id):
    state = run_workflow(sample_incident(
        video_id, violation_type="no_vest", confidence=0.5, occurrences=1,
        zone_seconds=0, near_machinery=0, history_count=0))
    assert state["risk"]["category"] in ("Low", "Medium")
    assert count("incidents") == 1 and count("notifications") == 0


def test_invalid_incident_is_not_saved(video_id):
    state = run_workflow(sample_incident(video_id, violation_type="flying"))
    assert not state["valid"] and state["errors"]
    assert count("incidents") == 0


def test_llm_reply_is_used(video_id, monkeypatch):
    reply = json.dumps({"summary": "Check the worker.", "corrective_actions": ["Wear a helmet"],
                        "preventive_measures": ["Brief the team"]})
    monkeypatch.setattr(recommendation_agent, "get_llm",
                        lambda: FakeListChatModel(responses=[reply]))
    state = run_workflow(sample_incident(video_id))
    assert state["recommendation"]["source"] == "LLM"
    assert state["recommendation"]["summary"] == "Check the worker."


def test_bad_llm_reply_falls_back(video_id, monkeypatch):
    monkeypatch.setattr(recommendation_agent, "get_llm",
                        lambda: FakeListChatModel(responses=["not json"]))
    state = run_workflow(sample_incident(video_id))
    assert state["recommendation"]["source"] == "rule-based template"
    assert state["errors"] and count("incidents") == 1
