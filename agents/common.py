import logging

logger = logging.getLogger("agents")

VIOLATION_NAMES = {
    "no_helmet": "Missing helmet",
    "no_vest": "Missing safety vest",
    "restricted_zone": "Restricted zone entry",
    "machinery_proximity": "Close to machinery (image space)",
}


def note(state, agent, message):
    """Return the state's log with one more entry."""
    logger.info("%s: %s", agent, message)
    return state.get("log", []) + [f"{agent}: {message}"]


def failed(state, agent, error):
    logger.exception("%s failed", agent)
    return {"errors": state.get("errors", []) + [f"{agent}: {error}"],
            "log": note(state, agent, "failed")}
