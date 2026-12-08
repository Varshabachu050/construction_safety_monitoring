"""Match PPE boxes to workers and decide each worker's PPE status.

A status is "missing" only when the model actually detects a no_helmet or
no_vest box. If nothing is detected (occlusion, small object, turned away)
the status stays "unknown".
"""

# part of the person box (top, bottom as fractions) where the item may appear
BODY_REGIONS = {
    "helmet": (-0.15, 0.40),
    "no_helmet": (-0.15, 0.40),
    "vest": (0.10, 0.80),
    "no_vest": (0.10, 0.80),
}


def _belongs_to(item_box, person_box, region):
    cx = (item_box[0] + item_box[2]) / 2
    cy = (item_box[1] + item_box[3]) / 2
    x1, y1, x2, y2 = person_box
    height = y2 - y1
    return x1 <= cx <= x2 and y1 + region[0] * height <= cy <= y1 + region[1] * height


def match_ppe(workers, detections):
    """Give every PPE box to at most one worker (the horizontally closest)."""
    items = [[] for _ in workers]
    for detection in detections:
        region = BODY_REGIONS.get(detection["label"])
        if region is None:
            continue
        candidates = [i for i, w in enumerate(workers)
                      if _belongs_to(detection["box"], w["box"], region)]
        if not candidates:
            continue
        item_x = (detection["box"][0] + detection["box"][2]) / 2
        best = min(candidates, key=lambda i: abs(
            item_x - (workers[i]["box"][0] + workers[i]["box"][2]) / 2))
        items[best].append(detection)
    return items


def ppe_status(items, present_label, missing_label, violation_confidence):
    present = max((i["confidence"] for i in items if i["label"] == present_label), default=0)
    missing = max((i["confidence"] for i in items if i["label"] == missing_label), default=0)
    if missing >= violation_confidence and missing > present:
        return "missing", missing
    if present and present >= missing:
        return "worn", present
    return "unknown", 0
