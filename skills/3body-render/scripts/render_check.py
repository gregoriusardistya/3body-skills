"""Check a finished render: exposure, clipped pixels, vertical drift and subject fill from the trace.

Usage:
    py -3 render_check.py view.png     (reads view.trace.json beside the image, adds check_ok and the scores to it; exit 1 on a bad frame)
The limits are below. A frame that is too dark, too bright, mostly clipped, or not vertical is a fault.
A trace with "fill" and "fill_band" (framing.json fill, written by the engine) also fails when fill is outside the band."""
import json
import sys
from pathlib import Path


LUMA_MIN, LUMA_MAX = 0.12, 0.75   # mean luminance range of a readable frame (0..1)
CLIP_MAX = 0.25                   # largest share of pure-black or pure-white pixels
DRIFT_MAX_PX = 0.5                # largest vertical drift in the trace


def check(png, trace=None):
    """Return {"ok", "faults", "mean_luminance", "black_clip", "white_clip", "vertical_drift_px", "fill"}."""
    png = Path(png)
    if not png.is_file():
        return {"ok": False, "faults": [f"image missing: {png}"]}
    if trace is None:
        tfile = png.with_suffix(".trace.json")
        if not tfile.is_file():
            return {"ok": False, "faults": [f"trace missing: {tfile.name}"]}
        trace = json.loads(tfile.read_text(encoding="utf-8"))
    from PIL import Image  # not in Blender's Python: the backend calls check_hist() instead
    return check_hist(Image.open(png).convert("L").histogram(), trace)


MAGENTA_MAX = 0.01  # share of the picture; Blender paints a missing texture magenta


def magenta(px):
    """Fault list for pixels (N, 3 or 4) in 0..1 (numpy): red and blue well above green."""
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    low = (r < b).choose(b, r)
    share = float(((low > 0.35) & (g < 0.75 * low)).mean())
    return [f"missing texture: {share:.1%} magenta pixels (limit {MAGENTA_MAX:.0%})"] if share > MAGENTA_MAX else []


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
    if drift is None or drift > DRIFT_MAX_PX:
        faults.append(f"vertical drift {drift} px (limit {DRIFT_MAX_PX})")
    fill, band = trace.get("fill"), trace.get("fill_band")
    if fill is not None and band and not band[0] <= fill <= band[1]:
        faults.append(f"subject fill {fill} outside {band}")
    return {"ok": not faults, "faults": faults, "mean_luminance": round(mean, 3), "black_clip": round(black, 4),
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
        trace.update(check_ok=r["ok"], **{k: r[k] for k in ("mean_luminance", "black_clip", "white_clip") if k in r})
        tfile.write_text(json.dumps(trace, indent=1, default=str), encoding="utf-8")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
