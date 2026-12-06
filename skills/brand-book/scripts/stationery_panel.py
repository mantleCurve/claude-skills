# Extend a composite's plain backdrop to the page panel's aspect (1216:952) so nothing is cropped.
# Extending the background is always better than cropping a flat-lay.
#   uv run --with opencv-python-headless --with numpy scripts/stationery_panel.py brand.json [name]   (default: stationery)
import pathlib, sys
import cv2, numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import Brand, config_path

B = Brand(config_path())
name = next((a for a in sys.argv[1:] if not a.endswith(".json")), "stationery")
C = B.out / "src" / "composites"
im = cv2.imread(str(C / f"{name}.png"))
if im is None:
    raise SystemExit(f"no composite {name}.png in {C}")
im = im.astype(np.float32)
H, W = im.shape[:2]
target = 1216 / 952
rng = np.random.default_rng(3)
if W / H > target:   # too wide: add backdrop above and below
    NH = round(W / target); top = (NH - H) // 2; bot = NH - H - top
    def band(rows, n):
        row = cv2.GaussianBlur(rows.mean(0, keepdims=True), (0, 0), 25)
        return np.repeat(row, n, 0) + rng.normal(0, 1.6, (n, W, 3))
    out = np.concatenate([band(im[:24], top), im, band(im[-24:], bot)], 0)
    for y in (top, top + H):
        out[y - 3:y + 3] = cv2.GaussianBlur(out[y - 6:y + 6], (0, 0), 1.5)[3:9]
else:                # too tall: add backdrop left and right
    NW = round(H * target); lft = (NW - W) // 2; rgt = NW - W - lft
    def band(cols, n):
        col = cv2.GaussianBlur(cols.mean(1, keepdims=True), (0, 0), 25)
        return np.repeat(col, n, 1) + rng.normal(0, 1.6, (H, n, 3))
    out = np.concatenate([band(im[:, :24], lft), im, band(im[:, -24:], rgt)], 1)
cv2.imwrite(str(C / f"{name}-panel.png"), np.clip(out, 0, 255).astype(np.uint8))
print(f"{name}-panel", out.shape)
