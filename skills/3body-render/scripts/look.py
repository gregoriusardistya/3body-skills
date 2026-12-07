"""Look of an image in numbers (S1b, blueprint section 13). numpy and PIL only: no model call, no network.

    analyze(image) -> dict    image: a file path or an RGB uint8 / float array; downscaled to <= 512 px first
    compare(render, target) -> {"deltas": {field: target - render}, "changes": [spec changes, at most 5]}
    suggest(look) -> {tuner field: value}   what a reference look sets in tune.py (source "reference")
    py -3 look.py analyze <image>  |  py -3 look.py compare <render> <target>

Measured: luminance median and percentiles, contrast, clipping, warmth (R-B)/(R+B) of mid tones and a kelvin
suggestion, saturation, sky share and horizon height (sky = top run of each column without a colour edge).
Guess (labelled by name): shadow hardness from the step at shadow edges, sun side from where shadows lie
against the objects, sun elevation class, key subject fill and centroid from a centre-surround contrast map."""
import json
import math
import sys
from pathlib import Path

import numpy as np

MAX_SIDE = 512
EDGE = 0.06  # colour step between rows that ends the sky run
SHADOW = 0.5  # shadow: luminance below this share of the median ground luminance
HARD = 0.35  # shadow hardness at or above this: direct sun
EV_MIN, KELVIN_MIN = 0.25, 500  # smallest exposure and kelvin gaps that give a change


def _load(src):
    if isinstance(src, (str, Path)):
        from PIL import Image
        im = Image.open(src).convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE), Image.BILINEAR)
        return np.asarray(im, np.float32) / 255.0
    a = np.asarray(src)
    a = a[..., :3].astype(np.float32) / (255.0 if a.dtype == np.uint8 else 1.0)
    step = max(1, math.ceil(max(a.shape[:2]) / MAX_SIDE))
    return a[::step, ::step]


def _blur(a, r):
    """Box blur with radius r (cumulative sums, edges clamped)."""
    if r < 1:
        return a
    p = np.pad(a, r, mode="edge")
    c = np.cumsum(np.cumsum(p, 0), 1)
    c = np.pad(c, ((1, 0), (1, 0)))
    k = 2 * r + 1
    h, w = a.shape
    return (c[k:k + h, k:k + w] - c[:h, k:k + w] - c[k:k + h, :w] + c[:h, :w]) / (k * k)


def _sky_run(rgb, luma):
    """Rows from the top of each column until the first colour edge; 0 when the top pixel is dark."""
    step = np.abs(np.diff(rgb, axis=0)).max(axis=2) > EDGE
    step = np.vstack([step, np.ones((1, rgb.shape[1]), bool)])
    run = step.argmax(axis=0) + 1
    run[luma[0] < 0.3] = 0
    return run


def _shadows(luma, ground):
    g = luma[ground]
    if g.size == 0:
        return np.zeros_like(ground), 0.0, 0.0
    med = float(np.median(g))
    mask = ground & (luma < SHADOW * med)
    share = float(mask.sum() / ground.sum())
    if share < 0.005:
        return mask, share, 0.0
    inner = mask.copy()
    inner[1:-1, 1:-1] = mask[1:-1, 1:-1] & mask[:-2, 1:-1] & mask[2:, 1:-1] & mask[1:-1, :-2] & mask[1:-1, 2:]
    edge = mask & ~inner
    gy, gx = np.gradient(luma)
    step = med - float(np.median(luma[mask]))
    hard = float(np.clip(2 * np.hypot(gx, gy)[edge].mean() / max(step, 1e-3), 0, 1))
    return mask, share, hard


def analyze(src):
    rgb = _load(src)
    h, w = rgb.shape[:2]
    luma = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    p05, med, p95 = (float(v) for v in np.percentile(luma, [5, 50, 95]))
    mid = (luma > 0.2) & (luma < 0.85)
    r, b = rgb[..., 0], rgb[..., 2]
    warmth = float(((r - b) / (r + b + 1e-3))[mid].mean()) if mid.any() else 0.0
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    run = _sky_run(rgb, luma)
    sky = np.arange(h)[:, None] < run[None, :]
    sky_share = float(sky.mean())
    ground = ~sky
    mask, sh_share, hard = _shadows(luma, ground)
    side = "none"
    obj = ground & ~mask & (np.abs(luma - np.median(luma[ground]) if ground.any() else 0) > 0.15 * med)
    if hard >= HARD and obj.any():
        dx = (np.nonzero(mask)[1].mean() - np.nonzero(obj)[1].mean()) / w
        side = "left" if dx > 0.03 else "right" if dx < -0.03 else "front-or-back"
    kelvin = int(round(min(12000, max(2500, 6500 - warmth * 10000)), -2))
    elev = "none" if hard < HARD else "low" if kelvin < 4500 or sh_share > 0.25 else "high" if sh_share < 0.08 else "mid"
    cs = np.abs(luma - _blur(luma, max(2, w // 16))) * ground
    sub = cs > max(float(np.percentile(cs[ground], 80)) if ground.any() else 1, 0.03)
    fill, centroid = 0.0, None
    if sub.sum() > 0.002 * h * w:
        ys, xs = np.nonzero(sub)
        x0, x1 = np.percentile(xs, [5, 95])
        y0, y1 = np.percentile(ys, [5, 95])
        fill, centroid = float((x1 - x0 + 1) * (y1 - y0 + 1) / (h * w)), [round(xs.mean() / w, 3), round(ys.mean() / h, 3)]
    out = {"size": [w, h], "luma_median": med, "luma_p05": p05, "luma_p95": p95, "contrast": p95 - p05,
           "clip_black": float((mx < 1 / 255).mean()), "clip_white": float((mn > 254 / 255).mean()),
           "warmth": warmth, "kelvin": kelvin, "saturation": float(((mx - mn) / (mx + 1e-3)).mean()),
           "sky_share": sky_share, "horizon": (1 - float(np.median(run)) / h) if sky_share > 0.02 else None,
           "shadow_share": sh_share, "shadow_hardness": hard, "sun_side": side, "sun_elevation": elev,
           "subject_fill": fill, "subject_centroid": centroid}
    return {k: round(v, 3) if isinstance(v, float) else v for k, v in out.items()}


def _as_look(x):
    return x if isinstance(x, dict) else analyze(x)


def suggest(a):
    """Tuner fields a reference look sets: mood, look.kelvin, and view when the horizon is clear."""
    out = {"mood": {"none": "overcast", "low": "golden-hour"}.get(a["sun_elevation"], "clear-noon"), "look.kelvin": a["kelvin"]}
    if a["horizon"] is None or a["horizon"] > 0.8:
        out["view"] = "aerial"
    elif a["horizon"] < 0.55:
        out["view"] = "eye"
    return out


def compare(render, target):
    """Deltas target - render, and the spec changes that move the render toward the target."""
    r, t = _as_look(render), _as_look(target)
    deltas = {k: round(t[k] - r[k], 3) for k in t if isinstance(t[k], (int, float)) and isinstance(r.get(k), (int, float))}
    ch = []
    ev = math.log2((t["luma_median"] + 0.01) / (r["luma_median"] + 0.01))
    if abs(ev) >= EV_MIN:
        ch.append({"field": "look.exposure_ev", "delta": round(ev, 1), "why": "median luminance"})
    if abs(deltas["kelvin"]) >= KELVIN_MIN:
        ch.append({"field": "look.kelvin", "delta": deltas["kelvin"], "why": "warm or cool balance"})
    t_sun, r_sun = t["sun_elevation"] != "none", r["sun_elevation"] != "none"
    if t_sun != r_sun:
        ch.append({"field": "mood", "value": suggest(t)["mood"], "why": "direct sun or soft light"})
    elif t_sun and abs(deltas["shadow_share"]) > 0.08:
        ch.append({"field": "look.sun_elevation_deg", "delta": -10 if deltas["shadow_share"] > 0 else 10, "why": "shadow length"})
    if abs(deltas["contrast"]) > 0.15:
        ch.append({"field": "look.haze", "delta": 0.1 if deltas["contrast"] < 0 else -0.1, "why": "contrast"})
    return {"deltas": deltas, "changes": ch[:5]}


if __name__ == "__main__":
    a = sys.argv[1:]
    res = analyze(a[1]) if a[:1] == ["analyze"] and len(a) == 2 else compare(a[1], a[2]) if a[:1] == ["compare"] and len(a) == 3 else None
    if res is None:
        print("usage: look.py analyze <image> | compare <render> <target>")
        sys.exit(0 if a[:1] in (["--help"], ["-h"]) else 2)
    print(json.dumps(res))
