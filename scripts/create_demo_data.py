"""Prepare things needed for a demonstration.

1. Trains the risk model on SYNTHETIC data.
2. With --image, makes a short video by moving a crop window across a real
   photo. The motion is artificial: it exercises the video pipeline and
   tracking, but it is not CCTV footage.

No incidents are written to the database by this script.
"""
import argparse
import sys
from pathlib import Path

import cv2
import imageio_ffmpeg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from risk_engine.risk_model import train


def make_pan_video(image_path, output, seconds=6, fps=15):
    image = cv2.imread(str(image_path))
    if image is None:
        raise SystemExit(f"Could not read {image_path}")
    scale = 960 / image.shape[1]
    image = cv2.resize(image, (960, int(image.shape[0] * scale) // 2 * 2))
    height, width = image.shape[:2]
    crop_w, crop_h = int(width * 0.9) // 2 * 2, int(height * 0.9) // 2 * 2

    output.parent.mkdir(parents=True, exist_ok=True)
    writer = imageio_ffmpeg.write_frames(str(output), (crop_w, crop_h), fps=fps,
                                         codec="libx264", pix_fmt_in="bgr24",
                                         macro_block_size=2)
    writer.send(None)
    total = seconds * fps
    for number in range(total):
        step = number / (total - 1)
        x = int((width - crop_w) * step)
        y = int((height - crop_h) * step)
        writer.send(image[y:y + crop_h, x:x + crop_w].tobytes())
    writer.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", help="photo to turn into a sample video")
    args = parser.parse_args()

    metrics = train()
    print(f"Risk model trained on synthetic data (accuracy {metrics['accuracy']})")
    if args.image:
        output = config.BASE_DIR / "data/sample_videos/sample_pan.mp4"
        make_pan_video(args.image, output)
        print(f"Sample video written to {output}")


if __name__ == "__main__":
    main()
