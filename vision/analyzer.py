"""Turns per-frame workers into confirmed violations.

Used by both the image and the video processor.
"""
from collections import deque

from vision.safety_checks import match_ppe, ppe_status
from vision.zone_detector import near_machinery, zone_containing

WINDOW = 10


class SafetyAnalyzer:
    def __init__(self, settings, zones, confirm_frames, frame_seconds):
        self.settings = settings
        self.zones = zones
        self.confirm_frames = confirm_frames
        self.frame_seconds = frame_seconds
        self.workers = {}
        self.incidents = {}
        self.history = {}

    def _worker(self, track_id, time):
        if track_id not in self.workers:
            self.workers[track_id] = {
                "track_id": track_id, "first_seen": time, "last_seen": time,
                "frames_seen": 0, "helmet_ok": 0, "helmet_missing": 0,
                "vest_ok": 0, "vest_missing": 0, "zone_seconds": 0.0,
            }
        return self.workers[track_id]

    def process(self, workers, detections, width, height, time):
        """Update statistics for one frame.

        Returns incidents confirmed in this frame (for saving evidence).
        """
        threshold = self.settings["violation_confidence"]
        machines = [d["box"] for d in detections if d["label"] == "machinery"]
        newly_confirmed = []

        for person, items in zip(workers, match_ppe(workers, detections)):
            record = self._worker(person["track_id"], time)
            record["last_seen"] = time
            record["frames_seen"] += 1

            active = {}
            for part, violation in (("helmet", "no_helmet"), ("vest", "no_vest")):
                status, score = ppe_status(items, part, violation, threshold)
                person[part] = status
                if status == "worn":
                    record[f"{part}_ok"] += 1
                elif status == "missing":
                    record[f"{part}_missing"] += 1
                    active[violation] = score

            zone = zone_containing(person["box"], self.zones, width, height)
            if zone:
                record["zone_seconds"] += self.frame_seconds
                active["restricted_zone"] = person["confidence"]
            close = near_machinery(person["box"], machines, self.settings["proximity_ratio"])
            if close:
                active["machinery_proximity"] = person["confidence"]
            person["violating"] = bool(active)

            newly_confirmed += self._update_violations(
                person["track_id"], active, time, zone, close)
        return newly_confirmed

    def _update_violations(self, track_id, active, time, zone, close):
        confirmed = []
        kinds = set(active) | {k for t, k in self.history if t == track_id}
        for kind in sorted(kinds):
            key = (track_id, kind)
            window = self.history.setdefault(key, deque(maxlen=WINDOW))
            window.append(kind in active)
            if kind not in active or sum(window) < self.confirm_frames:
                continue

            incident = self.incidents.get(key)
            if incident is None:
                incident = {
                    "track_id": track_id, "violation_type": kind,
                    "confidence": active[kind], "video_time": round(time, 2),
                    "occurrences": 1, "near_machinery": int(close),
                    "zone_name": zone if kind == "restricted_zone" else None,
                    "last_active": time, "evidence_name": None,
                }
                self.incidents[key] = incident
                confirmed.append(incident)
                continue

            # the same violation coming back after a pause is a repeat
            if time - incident["last_active"] > self.settings["repeat_gap_seconds"]:
                incident["occurrences"] += 1
            incident["last_active"] = time
            incident["confidence"] = max(incident["confidence"], active[kind])
            incident["near_machinery"] = int(incident["near_machinery"] or close)
        return confirmed

    def final_incidents(self):
        results = []
        for (track_id, _), incident in self.incidents.items():
            record = self.workers[track_id]
            item = {k: v for k, v in incident.items() if k != "last_active"}
            item["zone_seconds"] = round(record["zone_seconds"], 2)
            item["history_count"] = sum(1 for t, _ in self.incidents if t == track_id) - 1
            item["ppe_compliant"] = int(
                record["helmet_missing"] == 0 and record["vest_missing"] == 0)
            results.append(item)
        return results
