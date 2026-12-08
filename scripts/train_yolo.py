import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from detection.trainer import train


def main():
    parser = argparse.ArgumentParser(description="Train YOLO11n on the PPE dataset")
    parser.add_argument("--data", default=str(config.BASE_DIR / "data/processed/ppe.yaml"))
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="cpu", help="cpu, or 0 for the first GPU")
    args = parser.parse_args()

    target = train(args.data, args.epochs, args.imgsz, args.batch, args.device)
    print(f"Best weights copied to {target}. Select them on the Settings page.")


if __name__ == "__main__":
    main()
