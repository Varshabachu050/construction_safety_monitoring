import shutil
from pathlib import Path

from ultralytics import YOLO

import config


def train(data_yaml, epochs=50, image_size=640, batch=8, device="cpu"):
    base = config.YOLO_DIR / "yolo11n.pt"
    model = YOLO(str(base))
    result = model.train(data=str(data_yaml), epochs=epochs, imgsz=image_size,
                         batch=batch, device=device, workers=2,
                         project=str(config.BASE_DIR / "runs"), name="ppe")
    best = Path(result.save_dir) / "weights" / "best.pt"
    target = config.YOLO_DIR / "ppe_best.pt"
    shutil.copy(best, target)
    return target
