"""Grade a finished render: soft contrast curve, warm highlights and cool shadows, lifted blacks, soft
highlight roll-off, fine grain. No pixel clips. The original file is not changed. numpy; Pillow for files.

    apply(rgb float 0..1) -> graded float        file(png) -> path of <name>-graded.png
    Usage: py -3 grade.py <image.png>"""
import sys
from pathlib import Path

import numpy as np

# One preset. LIFT and TOP are the output black and white; CURVE blends a smoothstep S-curve.
LIFT, TOP, CURVE = 0.045, 0.965, 0.22
WARM, COOL = (0.018, 0.004, -0.018), (-0.012, 0.0, 0.016)  # RGB offsets on highlights and on shadows
GRAIN, SEED = 0.008, 7


def apply(rgb):
    a = np.asarray(rgb, np.float32)[..., :3]
    a = a + CURVE * (a * a * (3 - 2 * a) - a)
    a = LIFT + a * (TOP - LIFT)
    luma = (a @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    a = a + np.float32(WARM) * luma ** 2 + np.float32(COOL) * (1 - luma) ** 2
    grain = np.random.default_rng(SEED).normal(0, GRAIN, a.shape[:2]).astype(np.float32)[..., None]
    return np.clip(a + grain, 0.012, 0.99)


def file(png):
    from PIL import Image
    png = Path(png)
    out = png.with_name(f"{png.stem}-graded.png")
    rgb = np.asarray(Image.open(png).convert("RGB"), np.float32) / 255
    Image.fromarray((apply(rgb) * 255 + 0.5).astype(np.uint8)).save(out)
    return str(out)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) == 2 else 2)
    print(file(sys.argv[1]))
