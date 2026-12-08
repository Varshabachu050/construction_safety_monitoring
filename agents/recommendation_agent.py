from agents.common import failed, note
from agents.llm import ask_for_advice, get_llm

NAME = "Safety Recommendation Agent"

PRIORITY = {"Critical": "Immediate", "High": "Urgent",
            "Medium": "Soon", "Low": "Routine"}

STANDARD_ADVICE = {
    "no_helmet": (
        ["Verify on site and stop the worker's task until a helmet is worn.",
         "Issue an approved hard hat and check the chin strap fit."],
        ["Check helmets at the site entry.",
         "Cover head protection in the next toolbox talk."]),
    "no_vest": (
        ["Verify on site and give the worker a high-visibility vest."],
        ["Keep spare vests at the entry gate.",
         "Make vest checks part of the shift start routine."]),
    "restricted_zone": (
        ["Ask the worker to leave the restricted area.",
         "Confirm whether the worker holds a permit to be there."],
        ["Add barriers and warning signs around the zone.",
         "Brief all workers on restricted area boundaries."]),
    "machinery_proximity": (
        ["Check on site whether the worker is inside the machine's working area.",
         "Pause the machine if the worker is too close."],
        ["Mark separate walkways and machine routes.",
         "Use a banksman while machinery is moving."]),
}


def facts_for(incident, risk):
    lines = [
        f"Violation: {incident['violation_name']}",
        f"Worker tracking ID: {incident['track_id']}",
        f"Detection confidence: {incident['confidence']:.2f}",
        f"Separate occurrences: {incident.get('occurrences', 1)}",
        f"Seconds in restricted zone: {incident.get('zone_seconds', 0)}",
        f"Near machinery in image: {'yes' if incident.get('near_machinery') else 'no'}",
        f"Other violations by this worker: {incident.get('history_count', 0)}",
        f"Risk score: {risk['score']}/100 ({risk['category']})",
        f"Score breakdown: {risk['explanation']}",
    ]
    return "\n".join(lines)


def template_advice(incident, risk):
    corrective, preventive = STANDARD_ADVICE[incident["violation_type"]]
    corrective = list(corrective)
    if incident.get("occurrences", 1) > 1 or incident.get("history_count", 0):
        corrective.append("Speak with the worker about the repeated violations "
                          "and record the discussion.")
    summary = (f"{incident['violation_name']} was detected for worker "
               f"{incident['track_id']} with confidence {incident['confidence']:.2f}. "
               f"The risk is {risk['category']} ({risk['score']}/100).")
    return {"summary": summary, "corrective_actions": corrective,
            "preventive_measures": list(preventive), "source": "rule-based template"}


def safety_recommendation(state):
    incident, risk = state["incident"], state["risk"]
    errors = state.get("errors", [])
    advice = None
    try:
        llm = get_llm()
        if llm is not None:
            reply = ask_for_advice(llm, facts_for(incident, risk))
            advice = {**reply.model_dump(), "source": "LLM"}
    except Exception as error:
        errors = failed(state, NAME, f"LLM unavailable, used template ({type(error).__name__})")["errors"]

    advice = advice or template_advice(incident, risk)
    advice["priority"] = PRIORITY[risk["category"]]
    return {"recommendation": advice, "errors": errors,
            "log": note(state, NAME, f"{advice['priority']} advice from {advice['source']}")}
