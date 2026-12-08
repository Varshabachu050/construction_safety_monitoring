import cv2

from vision.zone_detector import to_pixels

GREEN = (70, 140, 40)
RED = (40, 40, 210)
BLUE = (180, 110, 30)
ORANGE = (0, 130, 230)
GREY = (110, 110, 110)


def _label(frame, text, x, y, color):
    scale = max(frame.shape[1] / 1600, 0.45)
    thickness = 1 if scale < 0.8 else 2
    (width, height), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
    y = max(y, height + 6)
    cv2.rectangle(frame, (x, y - height - 6), (x + width + 6, y), color, -1)
    cv2.putText(frame, text, (x + 3, y - 4), cv2.FONT_HERSHEY_SIMPLEX, scale,
                (255, 255, 255), thickness, cv2.LINE_AA)


def _color_for(label):
    if label.startswith("no_"):
        return RED
    if label == "machinery":
        return ORANGE
    if label == "person":
        return BLUE
    return GREEN


def draw_detections(frame, detections, zones=()):
    image = frame.copy()
    height, width = image.shape[:2]
    for zone in zones:
        polygon = to_pixels(zone["points"], width, height)
        cv2.polylines(image, [polygon], True, ORANGE, 2)
        _label(image, zone["name"], int(polygon[0][0]), int(polygon[0][1]), ORANGE)

    for item in detections:
        x1, y1, x2, y2 = (int(v) for v in item["box"])
        color = RED if item.get("violating") else _color_for(item["label"])
        name = item["label"]
        if item["label"] == "person" and item.get("track_id") is not None:
            name = f"worker {item['track_id']}"
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
        _label(image, f"{name} {item['confidence']:.2f}", x1, y1, color)
    return image
