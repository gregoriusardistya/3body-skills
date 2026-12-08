"""The camera, reference and approval rules of the skill as checks that refuse a `quality: final` render.

    card(spec) -> {"id", mood, camera, sun, north, materials}     the user approves it: spec.approved_card = id
    composition(rgb, trace, spec, view) / tone(rgb, reference)  -> [{"rule", "ok", "value", "need"}]
    round_report({"png", "trace", "spec"}) -> {"ok", "rules"}   each preview round; rule `regression` against the round before
    preflight(spec) -> {"ok", "rules"}   first preview round: the spec rules; final: card and the newest preview round
    Usage: py -3 gate.py card <spec.json> | final <spec.json> | check <round.png> <spec.json>
Limits are below. The tone limits come from tone statistics of architecture visualisations [inferred]."""
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

import grade
import look

LENS_MM = {"eye": (24, 35), "interior": (18, 24), "aerial": (24, 35, 50), "detail": (50, 85, 135)}  # views[].kind
EYE_M = (1.6, 1.7)
UNIFORM_MAX, UNIFORM_STEP, UNIFORM_COLS = 0.25, 0.03, 100
DENOISE_COLS = 400  # the median runs at this width, so that render noise does not split a surface
DROP_MAX = 0.30     # largest loss of subject luminance against the round before
THIRD_TOL = 0.08  # share of the frame height from a third line
DRIFT_MAX_PX = 0.5
TONE = {"black": ("luma_p05", 0.07, 0.25), "white": ("luma_p95", 0.72, 0.95), "saturation": ("saturation", 0.06, 0.35)}


def _rule(name, ok, value, need, **extra):
    return {"rule": name, "ok": bool(ok), "value": value, "need": need, **extra}


def load(path):
    """RGB float 0..1. Blender has no Pillow: there the picture is read through bpy."""
    try:
        from PIL import Image
        return np.asarray(Image.open(path).convert("RGB"), np.float32) / 255
    except ImportError:
        import bpy
        img = bpy.data.images.load(str(path), check_existing=False)
        img.colorspace_settings.name = "Non-Color"
        w, h = img.size
        px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)[::-1, :, :3]
        bpy.data.images.remove(img)
        return px


def _shrink(a, k):
    h, w = a.shape[0] // k, a.shape[1] // k
    return a[:h * k, :w * k, :3].reshape(h, k, w, k, 3).mean((1, 3))


def uniform_area(rgb):
    """Largest share of the frame in one even surface. A region that touches the top edge is sky: left out."""
    a = np.asarray(rgb, np.float32)
    a = a / 255 if np.asarray(rgb).dtype == np.uint8 else a
    a = _shrink(a, max(1, a.shape[1] // DENOISE_COLS))
    pad = np.pad(a, ((2, 2), (2, 2), (0, 0)), "edge")
    a = np.median(np.lib.stride_tricks.sliding_window_view(pad, (5, 5), (0, 1)), (-2, -1))
    s = _shrink(a, max(1, a.shape[1] // UNIFORM_COLS))
    h, w = s.shape[:2]
    right = (np.abs(np.diff(s, axis=1)).max(2) < UNIFORM_STEP).tolist()
    down = (np.abs(np.diff(s, axis=0)).max(2) < UNIFORM_STEP).tolist()
    seen, best = [[False] * w for _ in range(h)], 0
    for y in range(h):
        for x in range(w):
            if seen[y][x]:
                continue
            seen[y][x], stack, n, top = True, [(y, x)], 0, False
            while stack:
                cy, cx = stack.pop()
                n, top = n + 1, top or cy == 0
                for ny, nx, join in ((cy, cx + 1, cx + 1 < w and right[cy][cx]), (cy, cx - 1, cx > 0 and right[cy][cx - 1]),
                                     (cy + 1, cx, cy + 1 < h and down[cy][cx]), (cy - 1, cx, cy > 0 and down[cy - 1][cx])):
                    if join and not seen[ny][nx]:
                        seen[ny][nx] = True
                        stack.append((ny, nx))
            if not top:
                best = max(best, n)
    return round(best / (h * w), 3)


def composition(rgb, trace, spec, view):
    v = next(x for x in spec["views"] if x["name"] == view)
    kind, frame, out = v.get("kind", "eye"), trace.get("frame") or {}, spec["output"]
    mm = frame.get("lens_mm")
    rules = [_rule("lens", mm in LENS_MM.get(kind, ()), mm, f"{kind}: {LENS_MM.get(kind)} mm")]
    if kind == "eye":
        h = trace.get("eye_above_ground_m")
        rules.append(_rule("eye_height", h is not None and EYE_M[0] - 0.005 <= h <= EYE_M[1] + 0.005, h,
                           f"{EYE_M} m above the surface (null: not measured, set eye_height_m)"))
        # level camera + shift lens: shift_y is in half frame heights (render_core.camera_frame)
        y = round(0.5 + frame["shift_y"] / 2, 3) if "shift_y" in frame else None
        rules.append(_rule("horizon_third", y is not None and min(abs(y - 1 / 3), abs(y - 2 / 3)) <= THIRD_TOL, y,
                           f"horizon (share from top) within {THIRD_TOL} of 1/3 or 2/3"))
    d = trace.get("vertical_drift_px")
    rules.append(_rule("vertical_drift", d is not None and d <= DRIFT_MAX_PX, d, f"<= {DRIFT_MAX_PX} px"))
    u = uniform_area(rgb)
    rules.append(_rule("uniform_area", u < UNIFORM_MAX, u, f"largest even surface < {UNIFORM_MAX:.0%} of the frame"))
    light = trace.get("light") or {}
    if light.get("sun") is not None:
        src = (light.get("north") or {}).get("source", "missing")
        rules.append(_rule("north_source", src != "missing" and not src.startswith("assumption"), src,
                           "north from the model or the user (project.north_deg)"))
    return rules


def tone(rgb, reference):
    """Tone of the picture after the grade (the delivered picture) and the compare with the reference."""
    a = np.asarray(rgb)
    a = a.astype(np.float32) / 255 if a.dtype == np.uint8 else a
    now = look.analyze(grade.apply(a))
    rules = [_rule(n, lo <= now[k] <= hi, now[k], f"{lo}..{hi}") for n, (k, lo, hi) in TONE.items()]
    if reference and Path(reference).is_file():
        cmp_ = look.compare(now, load(reference))
        rules.append(_rule("reference", True, Path(reference).name, "compared", changes=cmp_["changes"]))
    else:
        rules.append(_rule("reference", False, reference, "spec.reference is an image file"))
    return rules


def card(spec):
    """What the user approves before a final. The id changes when any of it changes."""
    lenses = json.loads((Path(__file__).parents[1] / "data" / "lenses.json").read_text(encoding="utf-8"))
    cams = [{"view": v["name"], "kind": v.get("kind", "eye"),
             "lens_mm": v["camera"].get("lens_mm") or lenses.get(v["camera"].get("lens"), {}).get("mm"),
             **{k: v["camera"].get(k) for k in ("name", "eye", "target", "eye_height_m")}} for v in spec["views"]]
    project = spec.get("project") or {}
    north = (spec.get("site") or {}).get("north_deg", project.get("north_deg"))
    body = {"mood": spec.get("mood"), "camera": cams, "sun": spec.get("sun"),
            "north": "not set" if north is None else north,
            "materials": spec.get("materials") or {}, "look": (project.get("data") or {}).get("moods")}
    return {"id": hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:8], **body}


def check(png, trace, spec):
    rgb = load(png)
    return composition(rgb, trace, spec, trace["view"]) + tone(rgb, spec.get("reference"))


def subject_luma(rgb, trace):
    """Median luminance of the middle of the frame just above the horizon: where a level camera has the subject."""
    a = np.asarray(rgb)
    a = a.astype(np.float32) / 255 if a.dtype == np.uint8 else a
    h, w = a.shape[:2]
    y = min(h, max(h // 5, int(h * (0.5 + (trace.get("frame") or {}).get("shift_y", 0) / 2))))
    return float(np.median(a[y - h // 5:y, w // 4:3 * w // 4, :3] @ np.array([0.299, 0.587, 0.114], np.float32)))


def _better(old, new):
    """Names of the number rules that moved toward their target."""
    want = {n: (lo + hi) / 2 for n, (_, lo, hi) in TONE.items()} | {"uniform_area": 0, "vertical_drift": 0}
    was = {r["rule"]: r["value"] for r in old}
    return [r["rule"] for r in new if r["rule"] in want and None not in (r["value"], was.get(r["rule"]))
            and abs(r["value"] - want[r["rule"]]) < abs(was[r["rule"]] - want[r["rule"]]) - 0.005]


def regression(item, rules):
    """Compare with the newest earlier round of the view. A better number with a much darker subject is a fault.
    Writes trace gate.regression. Returns the rules to add (none without an earlier round of the same lens)."""
    png, trace = Path(item["png"]), item["trace"]
    m = re.match(r"round(\d+)", png.name)
    found = m and _newest(png.parent, trace["view"], below=int(m[1]))
    if not found or not found[0].is_file() or found[1].get("frame", {}).get("lens_mm") != trace["frame"].get("lens_mm"):
        return []
    was, now = subject_luma(load(found[0]), found[1]), subject_luma(load(png), trace)
    drop = round(1 - now / was, 3) if was else 0.0
    better = _better(check(found[0], found[1], item["spec"]), rules)
    res = {"flag": drop > DROP_MAX and bool(better), "against": found[0].name, "drop": drop, "improved": better}
    trace.setdefault("gate", {})["regression"] = res
    f = png.with_suffix(".trace.json")
    if f.is_file():
        f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), "gate": trace["gate"]}, indent=1), encoding="utf-8")
    return [_rule("regression", not res["flag"], drop,
                  f"subject luminance loses <= {DROP_MAX:.0%} against {found[0].name} (better there: {', '.join(better) or 'none'})")]


def round_report(item):
    """One finished preview {"png", "trace", "spec"}; a picture that cannot be read is a failed rule."""
    try:
        rules = check(item["png"], item["trace"], item["spec"])
        rules += regression(item, rules)
    except (OSError, KeyError, RuntimeError, StopIteration) as e:
        rules = [_rule("readable", False, str(e)[:200], "preview PNG and trace")]
    return {"ok": all(r["ok"] for r in rules), "rules": rules}


def _newest(folder, view, below=None):
    best = (-1, None)
    for f in Path(folder).glob("round*.trace.json"):
        m = re.match(r"round(\d+)", f.name)
        if m and int(m[1]) > best[0] and (below is None or int(m[1]) < below):
            t = json.loads(f.read_text(encoding="utf-8"))
            if t.get("view") == view:
                best = (int(m[1]), (f.with_name(f.name.replace(".trace.json", ".png")), t))
    return best[1]


def spec_rules(spec):
    """The rules that the spec alone answers, before a render."""
    rules = []
    for c in card(spec)["camera"]:
        kind, mm = c["kind"], c["lens_mm"]
        if mm is not None:  # a named model view has its lens in the model; round_report judges it
            rules.append(_rule("lens", mm in LENS_MM.get(kind, ()), mm, f"{kind}: {LENS_MM.get(kind)} mm"))
        if kind == "eye":
            h = c.get("eye_height_m")
            rules.append(_rule("eye_height", h is not None and EYE_M[0] <= h <= EYE_M[1], h, f"eye_height_m {EYE_M}"))
    if spec.get("sun"):
        north = card(spec)["north"]
        rules.append(_rule("north_source", north != "not set", north, "site.north_deg or project.north_deg"))
    ref = spec.get("reference")
    rules.append(_rule("reference", bool(ref) and Path(ref).is_file(), ref, "spec.reference is an image file"))
    return rules


def preflight(spec):
    if spec.get("quality") != "final":
        folder = (spec.get("output") or {}).get("dir")
        if not folder or any(_newest(folder, v["name"]) for v in spec.get("views", [])):
            return {"ok": True, "rules": []}
        rules, why = spec_rules(spec), str(spec.get("gate_override") or "").strip()
        ok = all(r["ok"] for r in rules)
        return {"ok": ok or bool(why), "rules": rules, **({"override": why} if why and not ok else {})}
    cid = card(spec)["id"]
    rules = [_rule("card", spec.get("approved_card") == cid, spec.get("approved_card"),
                   f"the user approves `gate.py card`; then approved_card = {cid}")]
    for v in spec["views"]:
        found = _newest(spec["output"]["dir"], v["name"])
        same = bool(found) and found[0].is_file() and card(found[1]["spec"])["id"] == cid
        rules.append(_rule("preview", same, found and found[0].name, f"a preview round of view {v['name']} with card {cid}"))
        if same:
            rules += check(found[0], found[1], spec)
    return {"ok": all(r["ok"] for r in rules), "rules": rules}


def require(spec):
    """Stop a render that does not pass preflight; the error has one line per rule."""
    g = preflight(spec)
    if not g["ok"]:
        head = "final gate" if spec.get("quality") == "final" else 'preview gate (fix, or set spec gate_override: "<reason>")'
        raise ValueError(head + ":\n" + "\n".join(
            f"{'pass' if r['ok'] else 'FAIL'} {r['rule']}: {r['value']} (need {r['need']})" for r in g["rules"]))


def main(argv):
    if not argv or argv[0] not in ("card", "final", "check") or len(argv) != (3 if argv[0] == "check" else 2):
        print(__doc__)
        return 0 if argv[:1] in (["-h"], ["--help"]) else 2
    spec = json.loads(Path(argv[-1]).read_text(encoding="utf-8"))
    if argv[0] == "card":
        res = card(spec)
    elif argv[0] == "final":
        res = preflight({**spec, "quality": "final"})
    else:
        trace = json.loads(Path(argv[1]).with_suffix(".trace.json").read_text(encoding="utf-8"))
        rules = check(argv[1], trace, spec)
        res = {"ok": all(r["ok"] for r in rules), "rules": rules}
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
