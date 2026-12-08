"""Check the dataset and write data/processed/ppe.yaml for training.

Works with the Ultralytics layout (images/train) and the Roboflow YOLO
export layout (train/images).
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp"}


def find_split(root, names):
    for name in names:
        for folder in (root / "images" / name, root / name / "images"):
            if folder.is_dir():
                return folder
    return None


def label_folder(image_folder):
    parts = list(image_folder.parts)
    index = len(parts) - 1 - parts[::-1].index("images")
    parts[index] = "labels"
    return Path(*parts)


def class_names(root):
    data = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))
    names = data["names"]
    return dict(enumerate(names)) if isinstance(names, list) else names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(config.BASE_DIR / "data/raw/construction-ppe"))
    root = Path(parser.parse_args().root).resolve()
    if not (root / "data.yaml").exists():
        raise SystemExit(f"No data.yaml in {root}. Run scripts/download_dataset.py first.")

    names = class_names(root)
    splits = {"train": find_split(root, ["train"]), "val": find_split(root, ["val", "valid"])}
    if None in splits.values():
        raise SystemExit("Training or validation images are missing")

    for split, folder in splits.items():
        images = [p for p in folder.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES]
        counts = Counter()
        for label_file in label_folder(folder).glob("*.txt"):
            for line in label_file.read_text().split("\n"):
                if line.strip():
                    counts[int(line.split()[0])] += 1
        print(f"\n{split}: {len(images)} images")
        for class_id, name in names.items():
            print(f"  {class_id:2d} {name:12s} {counts[class_id]} boxes")

    output = config.BASE_DIR / "data/processed/ppe.yaml"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(yaml.safe_dump({
        "path": root.as_posix(),
        "train": splits["train"].relative_to(root).as_posix(),
        "val": splits["val"].relative_to(root).as_posix(),
        "names": names,
    }, sort_keys=False))
    print(f"\nWrote {output}")


if __name__ == "__main__":
    main()
