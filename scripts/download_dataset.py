"""Download the Ultralytics Construction-PPE dataset (about 620 MB, CC BY 4.0)."""
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

URL = "https://github.com/ultralytics/assets/releases/download/v0.0.0/construction-ppe.zip"


def main():
    raw = config.BASE_DIR / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    archive = raw / "construction-ppe.zip"
    if not archive.exists():
        print(f"Downloading {URL}")
        partial = archive.with_suffix(".part")
        urllib.request.urlretrieve(URL, partial)
        partial.rename(archive)
    print("Extracting")
    with zipfile.ZipFile(archive) as zipped:
        zipped.extractall(raw)
    print(f"Dataset is in {raw / 'construction-ppe'}")


if __name__ == "__main__":
    main()
