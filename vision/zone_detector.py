"""Restricted zones and image-space proximity.

Zone points are stored as fractions of the frame (0 to 1) so that the same
zone works for any resolution of the same camera view.
"""
import cv2
import numpy as np


def validate_points(points):
    if not isinstance(points, list) or len(points) < 3:
        raise ValueError("A zone needs at least 3 points")
    cleaned = []
    for point in points:
        try:
            x, y = float(point[0]), float(point[1])
        except (TypeError, ValueError, IndexError, KeyError):
            raise ValueError("Each point must be a pair of numbers")
        if not (0 <= x <= 1 and 0 <= y <= 1):
            raise ValueError("Zone points must be between 0 and 1")
        cleaned.append([x, y])
    return cleaned


def to_pixels(points, width, height):
    return np.array([[x * width, y * height] for x, y in points], dtype=np.int32)


def foot_point(box):
    x1, _, x2, y2 = box
    return (x1 + x2) / 2, y2


def zone_containing(box, zones, width, height):
    """Name of the first zone that contains the worker's feet, or None."""
    point = foot_point(box)
    for zone in zones:
        polygon = to_pixels(zone["points"], width, height)
        if cv2.pointPolygonTest(polygon, point, False) >= 0:
            return zone["name"]
    return None


def box_gap(first, second):
    """Shortest pixel distance between two boxes (0 if they overlap)."""
    dx = max(first[0] - second[2], second[0] - first[2], 0)
    dy = max(first[1] - second[3], second[1] - first[3], 0)
    return float(np.hypot(dx, dy))


def near_machinery(person_box, machine_boxes, ratio):
    height = max(person_box[3] - person_box[1], 1)
    return any(box_gap(person_box, m) / height <= ratio for m in machine_boxes)
