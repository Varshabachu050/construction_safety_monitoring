"""Measure precision, recall and mAP on the validation images.

python -m detection.evaluator --data data/processed/ppe.yaml
"""
import argparse
import json

from ultralytics import YOLO

import config


def evaluate(weights, data_yaml, image_size=640, device="cpu"):
    model = YOLO(str(weights))
    metrics = model.val(data=str(data_yaml), imgsz=image_size, device=device,
                        workers=0, plots=False, verbose=False,
                        project=str(config.BASE_DIR / "runs"), name="val")
    per_class = {}
    for index, class_id in enumerate(metrics.box.ap_class_index):
        precision, recall, ap50, ap = metrics.box.class_result(index)
        per_class[model.names[int(class_id)]] = {
            "precision": round(float(precision), 3), "recall": round(float(recall), 3),
            "map50": round(float(ap50), 3), "map50_95": round(float(ap), 3)}
    return {
        "precision": round(float(metrics.box.mp), 3),
        "recall": round(float(metrics.box.mr), 3),
        "map50": round(float(metrics.box.map50), 3),
        "map50_95": round(float(metrics.box.map), 3),
        "image_size": image_size,
        "per_class": per_class,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=str(config.BASE_DIR / "data/processed/ppe.yaml"))
    parser.add_argument("--weights", default=str(config.YOLO_DIR / "ppe_best.pt"))
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()

    report = evaluate(args.weights, args.data, args.imgsz)
    output = config.YOLO_DIR / "evaluation.json"
    output.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
