"""LangGraph workflow.

detection -> risk -> recommendation -> reporting -> notification
    |                                      |
    +-- invalid: END        low or medium risk, or save failed: END
"""
from langgraph.graph import END, START, StateGraph

from agents.detection_agent import detection_analysis
from agents.notification_agent import supervisor_notification
from agents.recommendation_agent import safety_recommendation
from agents.reporting_agent import incident_reporting
from agents.risk_agent import risk_assessment
from agents.state import SafetyState


def after_detection(state):
    return "risk_assessment" if state.get("valid") else END


def after_reporting(state):
    if state.get("incident_id") and state["risk"]["category"] in ("High", "Critical"):
        return "supervisor_notification"
    return END


def build_graph():
    graph = StateGraph(SafetyState)
    graph.add_node("detection_analysis", detection_analysis)
    graph.add_node("risk_assessment", risk_assessment)
    graph.add_node("safety_recommendation", safety_recommendation)
    graph.add_node("incident_reporting", incident_reporting)
    graph.add_node("supervisor_notification", supervisor_notification)

    graph.add_edge(START, "detection_analysis")
    graph.add_conditional_edges("detection_analysis", after_detection,
                                ["risk_assessment", END])
    graph.add_edge("risk_assessment", "safety_recommendation")
    graph.add_edge("safety_recommendation", "incident_reporting")
    graph.add_conditional_edges("incident_reporting", after_reporting,
                                ["supervisor_notification", END])
    graph.add_edge("supervisor_notification", END)
    return graph.compile()


safety_graph = build_graph()


def run_workflow(incident):
    return safety_graph.invoke({"incident": incident, "errors": [], "log": []})
