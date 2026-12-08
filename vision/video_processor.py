import uuid

import cv2
import imageio_ffmpeg

import config
from detection.detector import get_detector
from tracking.tracker import WorkerTracker
from vision.analyzer import SafetyAnalyzer
from vision.visualization import draw_detections

MAX_OUTPUT_WIDTH = 1280
# tracks seen in fewer processed frames are treated as detector flicker
MIN_TRACK_FRAMES = 5


def video_info(path):
    capture = cv2.VideoCapture(str(path))
    ok, frame = capture.read()
    info = {
        "readable": ok,
        "fps": capture.get(cv2.CAP_PROP_FPS) or 25,
        "frame_count": int(capture.get(cv2.CAP_PROP_FRAME_COUNT)),
        "first_frame": frame,
    }
    capture.release()
    return info


def _output_size(width, height):
    scale = min(1.0, MAX_OUTPUT_WIDTH / width)
    # H.264 needs even dimensions
    return int(width * scale) // 2 * 2, int(height * scale) // 2 * 2


def process_video(path, settings, zones, on_progress=None, detector=None):
    info = video_info(path)
    if not info["readable"]:
        raise ValueError("The video could not be read")

    detector = detector or get_detector(settings)
    stride = max(int(settings["frame_stride"]), 1)
    output_fps = info["fps"] / stride
    height, width = info["first_frame"].shape[:2]
    size = _output_size(width, height)

    tracker = WorkerTracker(frame_rate=output_fps)
    analyzer = SafetyAnalyzer(settings, zones, settings["confirm_frames"], stride / info["fps"])

    result_name = f"{uuid.uuid4().hex}.mp4"
    writer = imageio_ffmpeg.write_frames(
        str(config.RESULT_DIR / result_name), size, fps=output_fps,
        codec="libx264", pix_fmt_in="bgr24", macro_block_size=2)
    writer.send(None)

    capture = cv2.VideoCapture(str(path))
    frame_number = processed = 0
    detections_log = []
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if frame_number % stride == 0:
                time = frame_number / info["fps"]
                boxes = detector.raw_boxes(frame)
                workers = tracker.update(boxes, detector.labels)
                others = [d for d in detector.to_detections(boxes, settings["confidence"])
                          if d["label"] != "person"]
                detections = workers + others

                confirmed = analyzer.process(workers, others, width, height, time)
                annotated = draw_detections(frame, detections, zones)
                for incident in confirmed:
                    name = f"{uuid.uuid4().hex}.jpg"
                    cv2.imwrite(str(config.EVIDENCE_DIR / name), annotated)
                    incident["evidence_name"] = name

                writer.send(cv2.resize(annotated, size).tobytes())
                detections_log += [dict(d, frame_number=frame_number) for d in detections]
                processed += 1
                if on_progress and processed % 5 == 0 and info["frame_count"]:
                    on_progress(min(int(frame_number * 90 / info["frame_count"]), 90))
            frame_number += 1
    finally:
        capture.release()
        writer.close()

    incidents = analyzer.final_incidents()
    incident_tracks = {i["track_id"] for i in incidents}
    min_frames = min(MIN_TRACK_FRAMES, processed)
    workers = [w for t, w in analyzer.workers.items()
               if w["frames_seen"] >= min_frames or t in incident_tracks]

    return {
        "result_name": result_name,
        "detections": detections_log,
        "workers": workers,
        "incidents": incidents,
        "frames_processed": processed,
        "duration_seconds": round(frame_number / info["fps"], 2),
    }
