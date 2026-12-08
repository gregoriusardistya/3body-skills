"""Check a finished render: exposure, clipped pixels, vertical drift and subject fill from the trace.

Usage:
    py -3 render_check.py view.png     (reads view.trace.json beside the image, adds check_ok and the scores to it; exit 1 on a bad frame)
The limits are below. A frame that is too dark, too bright, mostly clipped, or not vertical is a fault.
A trace with "fill" and "fill_band" (framing.json fill, written by the engine) also fails when fill is outside the band.
A broken picture fails and goes to "broken" (trace check.broken): magenta, NaN or black pixels, and, when the trace has
them, "plants_on" {layer: plant instances} on a road or paving layer and "bbox_by_category" {category: {name: largest bbox side m}} (old name "sizes")."""
import json
import re
import statistics
import sys
from pathlib import Path


LUMA_MIN, LUMA_MAX = 0.12, 0.75   # mean luminance range of a readable frame (0..1)
CLIP_MAX = 0.25                   # largest share of pure-black or pure-white pixels
DRIFT_MAX_PX = 0.5                # largest vertical drift in the trace
BLACK_MAX_LUMA = 0.02             # no pixel above this: the render is black
PAVED = re.compile(r"jalan|road|paving|perkerasan|asphalt|aspal", re.I)
SIZE_MAX = 3.0                    # times the median size of the category


def check(png, trace=None):
    """Return {"ok", "faults", "broken", "mean_luminance", "black_clip", "white_clip", "vertical_drift_px", "fill"}."""
    png = Path(png)
    if not png.is_file():
        return {"ok": False, "faults": [f"image missing: {png}"]}
    if trace is None:
        tfile = png.with_suffix(".trace.json")
        if not tfile.is_file():
            return {"ok": False, "faults": [f"trace missing: {tfile.name}"]}
        trace = json.loads(tfile.read_text(encoding="utf-8"))
    from PIL import Image  # not in Blender's Python: the backend calls check_hist() instead
    import numpy as np
    im = Image.open(png)
    out = check_hist(im.convert("L").histogram(), trace)
    bad = magenta(np.asarray(im.convert("RGB"), np.float32).reshape(-1, 3) / 255)
    out["broken"] += bad  # trace["check"]["broken"] is the same list
    out["faults"] += bad
    out["ok"] = not out["faults"]
    return out


MAGENTA_MAX = 0.001  # share of the picture; Blender paints a missing texture magenta


def magenta(px):
    """Fault list for pixels (N, 3 or 4) in 0..1 (numpy): NaN, or red and blue well above green."""
    nan = int((px[:, :3] != px[:, :3]).any(1).sum())
    if nan:
        return [f"broken: NaN in {nan} pixels"]
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    low = (r < b).choose(b, r)
    share = float(((low > 0.35) & (g < 0.75 * low)).mean())
    return [f"broken: missing texture, {share:.1%} magenta pixels (limit {MAGENTA_MAX:.1%})"] if share > MAGENTA_MAX else []


def scene_faults(trace):
    """Broken scene facts in the trace. A trace without "plants_on" or "sizes" is not judged on them."""
    out = [f"broken: {n} plant instances on {layer}" for layer, n in (trace.get("plants_on") or {}).items()
           if n and PAVED.search(layer)]
    for kind, sizes in {**(trace.get("sizes") or {}), **(trace.get("bbox_by_category") or {})}.items():
        mid = statistics.median(sizes.values()) if len(sizes) >= 3 else 0
        out += [f"broken: {kind} {name} is {v:g} m, more than {SIZE_MAX:g}x the median {mid:g} m"
                for name, v in sizes.items() if mid and v > SIZE_MAX * mid]
    return out


def check_hist(hist, trace):
    """Same limits on a 256-bin grey histogram. Returns the dict of check()."""
    faults, n = [], sum(hist)
    mean = sum(i * c for i, c in enumerate(hist)) / (255 * n)
    black, white = hist[0] / n, hist[255] / n
    drift = trace.get("vertical_drift_px")
    if mean < LUMA_MIN:
        faults.append(f"too dark: mean luminance {mean:.2f} < {LUMA_MIN}")
    if mean > LUMA_MAX:
        faults.append(f"too bright: mean luminance {mean:.2f} > {LUMA_MAX}")
    if black > CLIP_MAX or white > CLIP_MAX:
        faults.append(f"clipped: black {black:.0%}, white {white:.0%} (limit {CLIP_MAX:.0%})")
    broken = scene_faults(trace)
    if all(not c for c in hist[int(BLACK_MAX_LUMA * 255) + 1:]):
        broken.append("broken: black picture")
    faults += broken
    trace["check"] = {"broken": broken}
    if drift is None or drift > DRIFT_MAX_PX:
        faults.append(f"vertical drift {drift} px (limit {DRIFT_MAX_PX})")
    fill, band = trace.get("fill"), trace.get("fill_band")
    if fill is not None and band and not band[0] <= fill <= band[1]:
        faults.append(f"subject fill {fill} outside {band}")
    return {"ok": not faults, "faults": faults, "broken": broken, "mean_luminance": round(mean, 3), "black_clip": round(black, 4),
            "white_clip": round(white, 4), "vertical_drift_px": drift, "fill": fill}


def main(argv=None):
    argv = argv or sys.argv[1:]
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if not argv:
        print(__doc__)
        return 2
    r = check(argv[0])
    print(json.dumps(r, indent=1))
    tfile = Path(argv[0]).with_suffix(".trace.json")
    if tfile.is_file():  # flat score fields beside the render time, for the usage log
        trace = json.loads(tfile.read_text(encoding="utf-8"))
        trace.update(check_ok=r["ok"], check={"broken": r.get("broken", [])}, **{k: r[k] for k in ("mean_luminance", "black_clip", "white_clip") if k in r})
        tfile.write_text(json.dumps(trace, indent=1, default=str), encoding="utf-8")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
