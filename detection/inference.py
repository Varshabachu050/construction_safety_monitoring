"""Run the detector on one image from the command line.

python -m detection.inference path/to/image.jpg --output annotated.jpg
"""
import argparse

import cv2

import config
from detection.detector import get_detector
from vision.visualization import draw_detections


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("--output", default="annotated.jpg")
    args = parser.parse_args()

    frame = cv2.imread(args.image)
    if frame is None:
        raise SystemExit(f"Could not read image: {args.image}")

    settings = config.load_settings()
    detections = get_detector(settings).detect(frame, settings["confidence"])
    for item in detections:
        print(f"{item['label']:12s} {item['confidence']:.2f}")
    cv2.imwrite(args.output, draw_detections(frame, detections))
    print(f"{len(detections)} detections, saved to {args.output}")


if __name__ == "__main__":
    main()
