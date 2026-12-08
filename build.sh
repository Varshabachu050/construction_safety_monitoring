#!/usr/bin/env bash
# Render build command:  bash build.sh
set -euo pipefail

echo "==> Python: $(python --version)"
python -m pip install --upgrade pip

echo "==> 1/4 PyTorch (CPU-only build, much smaller than the default CUDA build)"
pip install "torch>=2.2,<3" "torchvision>=0.17,<1" --index-url https://download.pytorch.org/whl/cpu

echo "==> 2/4 Project requirements"
pip install -r requirements.txt

echo "==> 3/4 Headless OpenCV (Ultralytics installs the GUI build, servers cannot load it)"
pip uninstall -y opencv-python opencv-contrib-python opencv-python-headless || true
pip install --no-cache-dir --no-deps opencv-python-headless==4.11.0.86

echo "==> 4/4 Sanity checks (the build fails here, not after going live)"
for f in models/yolo/yolo11n.pt models/yolo/ppe_best.pt models/risk/risk_model.joblib; do
  test -s "$f" || { echo "MISSING MODEL FILE: $f  (check .gitignore did not exclude it)"; exit 1; }
done
python - <<'PY'
import cv2, torch, ultralytics, sklearn, langgraph
assert torch.version.cuda is None, "A CUDA build of PyTorch was installed; expected CPU-only"
print("torch", torch.__version__, "| cv2", cv2.__version__, "| ultralytics", ultralytics.__version__,
      "| scikit-learn", sklearn.__version__)
PY
echo "==> Build finished"
