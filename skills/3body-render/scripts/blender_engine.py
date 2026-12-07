"""Blender engine seam (S3a, blueprint sections 10, 12 and 14). Pure parts work without Blender; the parts
marked [bpy] run inside the open Blender (backend_blender calls them).

    make_clear(box, cast) -> clear(eye, target) -> blocked share 0..1 over 9 sample points on the subject box
    context_plan(roles, style) -> {"muted": [layers], "hidden": [layers]}   subject layers never change
    import_key(model, sha) / reuse(names, key)   the glTF import is kept while the model bytes are the same
    wait_traces(paths, since, timeout_s) and short_trace(traces, looks, wall_s)   blender_render(wait=true)
    trim_ev(median, band) and Clock   exposure trim of a preview and the time per step in the trace
    [bpy] remember(objs), style_context(...), bvh_clear(...), reframe(...), look_numbers(png), check_png(png, trace),
          exposure_trim(scene, png, view, state, band)

cast(origin, unit_direction, distance) -> hit distance or None. A sample is blocked when a non-subject
object is hit more than EPS_M before the sample point. A sample under context (a ray down from BURY_UP m over
the subject box hits a non-subject object first, e.g. terrain over a low point) no eye can see: it is left out.
All samples buried gives 1.0."""
import colorsys
import json
import math
import time
from pathlib import Path

import framing as fm
from blender_bridge import scripts_hash

MAX_ROUNDS = 3  # preview rounds per view; spec output.max_rounds overrides
HOLD_EXPOSURE = False  # render_code sets it: an exposure in the spec is never trimmed
CONTEXT_STYLES = ("muted", "keep", "hidden")
LOOK_KEYS = ("luma_median", "contrast", "saturation", "kelvin", "subject_fill", "sky_share")
HEIGHTS = (0.4, 0.65, 0.9)  # sample heights as a share of the subject box: low points sit in the terrain
EPS_M = 0.5
BURY_UP = 100.0
VIEW_SHOT = {"eye": "hero", "hero": "hero", "aerial": "aerial"}
TIMING_KEYS = ("hash", "import_or_reuse", "bvh", "setup", "render", "check")
TRIM_GAMMA = 2.2  # display value ~ scene light ^ (1 / 2.2): EV = 2.2 x log2(target / median) [guess, checked live]
TRIM_CAP_EV = 2.0


class Clock:
    """Seconds per step: lap(key) adds the time since the last lap to key. In a round, setup of the 2nd view
    also holds the check of the 1st view."""
    def __init__(self, now=time.time):
        self.now, self.t, self.last = now, {}, now()

    def lap(self, key):
        """key None: start the next lap without a record."""
        n = self.now()
        if key:
            self.t[key] = round(self.t.get(key, 0.0) + n - self.last, 2)
        self.last = n


def trim_ev(median, band):
    """EV that moves the median luminance to the middle of band; 0 inside the band."""
    if median < 0.02:  # an unreadable or black frame is a fault, not a dark picture: trimming would wash it out
        return 0.0
    if median is None or band[0] <= median <= band[1]:
        return 0.0
    ev = TRIM_GAMMA * math.log2(sum(band) / 2 / max(median, 1e-3))
    return round(max(-TRIM_CAP_EV, min(TRIM_CAP_EV, ev)), 2)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(rgb):
    return "#" + "".join(f"{round(min(max(c, 0), 1) * 255):02x}" for c in rgb)


def sample_points(box, eye, target):
    """3 positions across the view (80% of the box half width) x 3 heights, clamped into the box."""
    c = [(box[0] + box[3]) / 2, (box[1] + box[4]) / 2]
    fx, fy = target[0] - eye[0], target[1] - eye[1]
    n = math.hypot(fx, fy) or 1.0
    rx, ry = fy / n, -fx / n  # horizontal right vector of the view
    hw = max(abs((x - c[0]) * rx + (y - c[1]) * ry) for x in (box[0], box[3]) for y in (box[1], box[4]))
    out = []
    for s in (-0.8, 0.0, 0.8):
        for h in HEIGHTS:
            p = [c[0] + rx * s * hw, c[1] + ry * s * hw, box[2] + h * (box[5] - box[2])]
            out.append([min(max(p[i], box[i]), box[i + 3]) for i in range(3)])
    return out


def _hit(cast, a, b):
    d = [b[i] - a[i] for i in range(3)]
    dist = math.sqrt(sum(v * v for v in d))
    hit = cast(a, [v / dist for v in d], dist) if dist > 1e-6 else None
    return hit is not None and hit < dist - EPS_M


def make_clear(box, cast):
    def clear(eye, target):
        pts = [p for p in sample_points(box, eye, target) if not _hit(cast, [p[0], p[1], box[5] + BURY_UP], p)]
        if not pts:
            return 1.0
        return round(sum(_hit(cast, eye, p) for p in pts) / len(pts), 4)
    return clear


def context_plan(roles, style):
    if style not in CONTEXT_STYLES:
        raise ValueError(f"context_style {style!r} is not one of {CONTEXT_STYLES}")
    ctx = sorted(n for n, r in roles.items() if r == "context")
    return {"muted": ctx if style == "muted" else [], "hidden": ctx if style == "hidden" else []}


def muted_pbr(pbr, saturation, value):
    """The preset with its colour saturation times `saturation` and its HSV value set to `value`."""
    h, s, _ = colorsys.rgb_to_hsv(*hex_rgb(pbr["base_color"]))
    return {**pbr, "base_color": _hex(colorsys.hsv_to_rgb(h, s * saturation, value))}


def import_key(model, sha):
    return f"MODEL::{Path(model).name}::{sha[:16]}"


def reuse(names, key):
    return key in set(names)


def wait_traces(paths, since, timeout_s=900, sleep=time.sleep, now=time.time, poll_s=0.5):
    """Block until every trace file is written after `since` (the render is complete or cancelled)."""
    end = now() + timeout_s
    while True:
        done = [str(p) for p in paths if Path(p).is_file() and Path(p).stat().st_mtime >= since]
        if len(done) == len(paths):
            return {"done": done, "timed_out": False}
        if now() >= end:
            return {"done": done, "timed_out": True}
        sleep(poll_s)


def short_trace(traces, looks, wall_s, timed_out=False):
    """About 300 tokens: what the agent needs to judge a round. The full trace stays beside the PNG."""
    views, warns = [], ["timed_out"] if timed_out else []
    for t, lk in zip(traces, looks):
        views.append({"view": t.get("view"), "image": t.get("image"), "device": t.get("device"),
                      "compute_type": t.get("compute_type"), "samples": t.get("samples"),
                      "seconds": t.get("render_seconds"), "check_ok": t.get("check_ok"), "faults": t.get("check_faults"),
                      "mean_luminance": t.get("mean_luminance"), "drift_px": t.get("vertical_drift_px"),
                      "blocked": t.get("blocked"), "turn_deg": t.get("turn_deg"), "hero_fallback": t.get("hero_fallback"),
                      "fill": t.get("fill"), "exposure_ev": t.get("exposure_ev"), "exposure_trim": t.get("exposure_trim"),
                      "look": {k: lk[k] for k in LOOK_KEYS if k in lk} if lk else None})
        warns += [w for w in ("cpu_render",) if t.get("device") != "GPU"] + (["cancelled"] if t.get("cancelled") else [])
        warns += [w for w in t.get("warnings", []) if w not in warns]
    first = traces[0] if traces else {}
    ok = bool(views) and not warns and all(v["check_ok"] for v in views)
    return {"ok": ok, "wall_seconds": round(wall_s, 1), "reused_import": first.get("reused_import"),
            "context_style": first.get("context_style"), "timing": first.get("timing"), "views": views,
            "warnings": sorted(set(warns))}


def host_looks(pngs):
    """look numbers read in this process (no bridge round trip). None when a PNG cannot be read here."""
    try:
        import look
        return [{k: v for k, v in look.analyze(str(p)).items() if k in LOOK_KEYS} for p in pngs]
    except Exception:
        return None


def _gate(send, name, arg):
    """gate.<name>(arg) in this process, or in Blender when this host has no numpy and Pillow (the MCP server)."""
    try:
        import numpy, PIL  # noqa: F401
        import gate
        return getattr(gate, name)(arg)
    except ImportError:
        r = send(f"import importlib, gate\nresult = importlib.reload(gate).{name}({arg!r})", timeout=300)
        if not r.get("ok"):
            return {"ok": False, "rules": [], "error": (r.get("error") or "")[-300:]}
        return r["result"]


def _ledger(spec):
    return Path(spec["output"]["dir"]) / "rounds.json"


def _used(ledger):
    return json.loads(ledger.read_text(encoding="utf-8")) if ledger.is_file() else {}


def round_budget(spec, override):
    """{view: index of this preview round}. ValueError when a view is past output.max_rounds without a reason.
    The count lives in <output.dir>/rounds.json. A final has no budget."""
    out = spec.get("output") or {}
    if spec.get("quality") == "final" or not out.get("dir"):
        return {}
    used, limit = _used(_ledger(spec)), out.get("max_rounds", MAX_ROUNDS)
    rounds = {v["name"]: used.get(v["name"], 0) + 1 for v in spec.get("views", [])}
    over = sorted(n for n, i in rounds.items() if i > limit)
    if over and not (override or "").strip():
        raise ValueError(f"round budget: view {', '.join(over)} had {limit} preview rounds (output.max_rounds). "
                         'Stop and report, or run: blender_client.py render <spec> --override "<reason>"')
    return rounds


def stamp(path, process, rounds, override):
    """Add the process and round keys to a written trace. RAM of a used Blender is not a measurement: drop it."""
    t = json.loads(Path(path).read_text(encoding="utf-8"))
    t.update(process)
    if t.get("view") in rounds:
        t["round_index"] = rounds[t["view"]]
    if override:
        t["override"] = override
    if not process.get("fresh_process"):
        t.pop("ram_mb", None)
        t.pop("ram_stages", None)
    Path(path).write_text(json.dumps(t, indent=1, default=str), encoding="utf-8")
    return t


def explicit_exposure(spec_path):
    """True when the spec itself sets the exposure of its mood (tune.py field look.exposure_ev)."""
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    moods = ((spec.get("project") or {}).get("data") or {}).get("moods") or {}
    return "exposure_ev" in (moods.get(spec.get("mood")) or {})


def render_wait(spec_path, send, code, timeout_s=900, override=None, info=None):
    """blender_render(wait=true): start the render, wait in this process, return the short trace.
    info (a dict) gets "images" as soon as the render starts, so a caller with its own time limit can name them."""
    f = Path(spec_path)
    spec = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    if spec.get("quality") == "final":
        g = _gate(send, "preflight", spec)
        if not g["ok"]:
            return {"ok": False, "error": "final gate", "gate": g}
    try:
        rounds = round_budget(spec, override)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    t0 = time.time()
    r = send(code)
    if not r.get("ok"):
        return {"ok": False, "error": (r.get("error") or "")[-600:]}
    pngs = r["result"]["images"]
    if info is not None:
        info["images"] = pngs
    if rounds:  # count a round only when Blender started it
        ledger = _ledger(spec)
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text(json.dumps({**_used(ledger), **rounds}), encoding="utf-8")
    traces = [Path(p).with_name(Path(p).stem + ".trace.json") for p in pngs]
    w = wait_traces(traces, since=t0 - 1, timeout_s=timeout_s)
    process = {k: r["result"].get(k) for k in ("pid", "fresh_process")}
    full = [stamp(p, {**process, "scripts_hash": scripts_hash()}, rounds, override) for p in w["done"]]
    looks = host_looks([t["image"] for t in full])
    if looks is None:  # no Pillow on this host: ask Blender, with a short limit so the wait cannot hang
        lk = send(f"import blender_engine as be\nresult = [be.look_numbers(p) for p in {[t['image'] for t in full]!r}]", timeout=120)
        looks = lk["result"] if lk.get("ok") else [None] * len(full)
    out = short_trace(full, looks, time.time() - t0, w["timed_out"])
    out["fresh_process"] = process["fresh_process"]
    for v, t in zip(out["views"], full):
        v["round_index"] = t.get("round_index")
    if spec.get("quality") == "final":
        try:
            import grade
            out["graded"] = [grade.file(t["image"]) for t in full]
        except ImportError:
            out["warnings"].append("not graded: run grade.py on the final PNG")
    elif spec:  # every round: the gate rules that fail now, and the changes toward the reference
        for v, t in zip(out["views"], full):
            rules = _gate(send, "round_report", {"png": t.get("image"), "trace": t, "spec": spec}).get("rules", [])
            v["gate_failed"] = [{k: x[k] for k in ("rule", "value")} for x in rules if not x["ok"]]
            v["reference_changes"] = next((x["changes"] for x in rules if "changes" in x), None)
    return out


# ---- [bpy] parts: called inside Blender by backend_blender ----

def remember(objs):
    """First import: store each object's material names. Reuse: put them back and show the object again,
    so the style of the round before does not stay on a reused import."""
    import bpy
    for o in objs:
        if "3body_mats" not in o:
            o["3body_mats"] = [m.name if m else "" for m in o.data.materials]
            continue
        o.hide_render = False
        o.data.materials.clear()
        for n in o["3body_mats"]:
            o.data.materials.append(bpy.data.materials.get(n) if n else None)


def style_context(objs, roles, data, purpose, layer, material):
    """Apply framing.json context_style to context layers. material(pbr) -> a Blender material."""
    fr = data["framing"][purpose]
    plan = context_plan(roles, fr["context_style"])
    cm = fr["context_muted"]
    mat = material(muted_pbr(data["materials"][cm["material"]], cm["saturation"], cm["value"])) if plan["muted"] else None
    for o in objs:
        if layer(o) in plan["hidden"]:
            o.hide_render = True
        elif layer(o) in plan["muted"]:
            o.data.materials.clear()
            o.data.materials.append(mat)
    return fr["context_style"]


def bvh_clear(objs, roles, box, layer):
    """clear() on a BVH of the rendered non-subject meshes. None when the subject box is unknown."""
    if not box:
        return None
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    verts, polys, dg = [], [], bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if roles.get(layer(o), "subject") == "subject" or o.hide_render:
            continue
        me = o.evaluated_get(dg).to_mesh()
        n = len(verts)
        verts += [o.matrix_world @ v.co for v in me.vertices]
        polys += [[n + i for i in p.vertices] for p in me.polygons]
        o.evaluated_get(dg).to_mesh_clear()
    if not polys:
        return lambda eye, target: 0.0
    bvh = BVHTree.FromPolygons(verts, polys)

    def cast(o, d, dist):
        hit = bvh.ray_cast(Vector(o), Vector(d), dist)
        return None if hit[0] is None else hit[3]
    return make_clear(box, cast)


def reframe(spec, ctx, data, clear, ground_z):
    """Check each view with clear(); a blocked hero or aerial view is framed again by framing.shots with the
    engine clear() (turns, then the fallback ladder). Return {view: {blocked, turn_deg, hero_fallback, fallback,
    fill, fill_band, warnings}} for the trace. An eye-level eye stands at subject-box bottom + h in framing.shots;
    here it stands at the ground under it + h (h up to the highest raise_eye_m; an aerial eye is not lifted)."""
    out, box = {}, ctx.get("subject_box")
    purpose = spec.get("purpose", "presentation")
    fr = data["framing"][purpose]
    top = max(fr["fallback"]["raise_eye_m"] + [fr["eye_height_m"]]) + 0.01
    for v in spec["views"]:
        cam = v["camera"]
        if clear is None or cam.get("source") != "explicit":
            continue

        def lifted(eye, target, h=None):
            h = h if h is not None else eye[2] - box[2]
            z = ground_z(*eye[:2]) if "eye_height_m" in cam and h <= top else None
            return clear([eye[0], eye[1], z + h] if z is not None else eye, target)
        share, turn, rec = lifted(cam["eye"], cam["target"], cam.get("eye_height_m")), 0, {}
        if share > fm.BLOCKED_MAX and v["name"] in VIEW_SHOT:
            shot = fm.shots(ctx, purpose, {"views": [VIEW_SHOT[v["name"]]], "lens_mm": cam["lens_mm"]}, data, lifted)[0]
            v["camera"] = {**{k: x for k, x in cam.items() if k != "eye_height_m"}, **fm.spec_view(shot)["camera"]}
            v["vertical_correction"] = shot["vertical_correction"]
            share, turn = shot["blocked"], shot["turn_deg"]
            rec = {"hero_fallback": shot["hero_fallback"], "fallback": shot["fallback"]}
        c = dict(v["camera"])
        if c.get("eye_height_m") is not None:
            z = ground_z(*c["eye"][:2])
            c["eye"] = [c["eye"][0], c["eye"][1], (z if z is not None else box[2]) + c["eye_height_m"]]
        warns = (["blocked_view"] if share > fm.BLOCKED_MAX else []) + (
            ["hero_is_aerial"] if rec.get("hero_fallback") == "aerial" else [])
        fill = fm.fill_of(c, v.get("vertical_correction", True), box)
        out[v["name"]] = {"blocked": share, "turn_deg": turn, **rec, "warnings": warns}
        if fill != float("inf"):  # an eye inside the subject box (a fixed view on the site) has no fill to check
            out[v["name"]].update(fill=fill, fill_band=fr["fill"])
    return out


def look_numbers(png):
    """look.analyze on the PNG read through Blender (Blender has numpy, not Pillow)."""
    import bpy
    import numpy as np
    import look
    img = bpy.data.images.load(str(png), check_existing=False)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]  # Blender rows run bottom-up
    bpy.data.images.remove(img)
    a = look.analyze(px)
    return {k: a[k] for k in LOOK_KEYS if k in a}


def check_png(png, trace):
    """render_check on the finished file. Blender has no Pillow, so the grey histogram comes from numpy."""
    import bpy
    import numpy as np
    import render_check
    img = bpy.data.images.load(str(png), check_existing=False)
    img.colorspace_settings.name = "Non-Color"  # read the stored 8-bit values, as Pillow does
    px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)
    bpy.data.images.remove(img)
    grey = (px[:, 0] * 0.299 + px[:, 1] * 0.587 + px[:, 2] * 0.114).clip(0, 1)
    out = render_check.check_hist(np.bincount((grey * 255 + 0.5).astype(int), minlength=256).tolist(), trace)
    out["faults"] += render_check.magenta(px)
    out["ok"] = not out["faults"]
    return out


def exposure_trim(scene, png, view, state, band):
    """One correction per preview round: a median luminance outside band trims scene exposure and the view
    renders once more. Return True for the second render. The record goes to view["exposure_trim"]."""
    if HOLD_EXPOSURE or state.get("done"):
        return False
    m = look_numbers(png).get("luma_median")
    ev = trim_ev(m, band)
    if not ev:
        return False
    state["done"] = True
    scene.view_settings.exposure += ev
    view["exposure_trim"] = {"luma_median": round(m, 3), "ev": ev, "band": band}
    return True
