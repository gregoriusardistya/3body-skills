"""Blender engine seam (S3a, blueprint sections 10, 12 and 14). Pure parts work without Blender; the parts
marked [bpy] run inside the open Blender (backend_blender calls them).

    make_clear(box, cast) -> clear(eye, target) -> blocked share 0..1 over 9 sample points on the subject box
    context_plan(roles, style) -> {"muted": [layers], "hidden": [layers]}   subject layers never change
    import_key(model, sha) / reuse(names, key)   the glTF import is kept while the model bytes are the same
    wait_traces(paths, since, timeout_s) and short_trace(traces, looks, wall_s)   blender_render(wait=true)
    [bpy] remember(objs), style_context(...), bvh_clear(...), reframe(...), look_numbers(png)

cast(origin, unit_direction, distance) -> hit distance or None. A sample is blocked when a non-subject
object is hit more than EPS_M before the sample point."""
import colorsys
import json
import math
import time
from pathlib import Path

import framing as fm

CONTEXT_STYLES = ("muted", "keep", "hidden")
LOOK_KEYS = ("luma_median", "contrast", "saturation", "kelvin", "subject_fill", "sky_share")
HEIGHTS = (0.4, 0.65, 0.9)  # sample heights as a share of the subject box: low points sit in the terrain
EPS_M = 0.5
VIEW_SHOT = {"eye": "hero", "hero": "hero", "aerial": "aerial"}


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


def make_clear(box, cast):
    def clear(eye, target):
        pts = sample_points(box, eye, target)
        blocked = 0
        for p in pts:
            d = [p[i] - eye[i] for i in range(3)]
            dist = math.sqrt(sum(v * v for v in d))
            hit = cast(eye, [v / dist for v in d], dist) if dist > 1e-6 else None
            blocked += hit is not None and hit < dist - EPS_M
        return round(blocked / len(pts), 4)
    return clear


def context_plan(roles, style):
    if style not in CONTEXT_STYLES:
        raise ValueError(f"context_style {style!r} is not one of {CONTEXT_STYLES}")
    ctx = sorted(n for n, r in roles.items() if r == "context")
    return {"muted": ctx if style == "muted" else [], "hidden": ctx if style == "hidden" else []}


def muted_pbr(pbr, saturation):
    """The preset with its colour saturation times `saturation` and its value lifted to at least 0.8."""
    h, s, v = colorsys.rgb_to_hsv(*hex_rgb(pbr["base_color"]))
    return {**pbr, "base_color": _hex(colorsys.hsv_to_rgb(h, s * saturation, max(v, 0.8)))}


def import_key(model, sha):
    return f"MODEL::{Path(model).name}::{sha[:16]}"


def reuse(names, key):
    return key in set(names)


def wait_traces(paths, since, timeout_s=900, sleep=time.sleep, now=time.time, poll_s=2):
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
                      "blocked": t.get("blocked"), "turn_deg": t.get("turn_deg"),
                      "look": {k: lk[k] for k in LOOK_KEYS if k in lk} if lk else None})
        warns += [w for w in ("cpu_render",) if t.get("device") != "GPU"] + (["cancelled"] if t.get("cancelled") else [])
        warns += [w for w in t.get("warnings", []) if w not in warns]
    first = traces[0] if traces else {}
    ok = bool(views) and not warns and all(v["check_ok"] for v in views)
    return {"ok": ok, "wall_seconds": round(wall_s, 1), "reused_import": first.get("reused_import"),
            "context_style": first.get("context_style"), "views": views, "warnings": sorted(set(warns))}


def render_wait(spec_path, send, code, timeout_s=900):
    """blender_render(wait=true): start the render, wait in this process, return the short trace."""
    t0 = time.time()
    r = send(code)
    if not r.get("ok"):
        return {"ok": False, "error": (r.get("error") or "")[-600:]}
    pngs = r["result"]["images"]
    traces = [Path(p).with_name(Path(p).stem + ".trace.json") for p in pngs]
    w = wait_traces(traces, since=t0 - 1, timeout_s=timeout_s)
    full = [json.loads(Path(p).read_text(encoding="utf-8")) for p in w["done"]]
    lk = send(f"import blender_engine as be\nresult = [be.look_numbers(p) for p in {[t['image'] for t in full]!r}]")
    looks = lk["result"] if lk.get("ok") else [None] * len(full)
    return short_trace(full, looks, time.time() - t0, w["timed_out"])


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
    mat = material(muted_pbr(data["materials"][cm["material"]], cm["saturation"])) if plan["muted"] else None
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
    engine clear(). Return {view: {blocked, turn_deg}} for the trace."""
    out = {}
    for v in spec["views"]:
        cam = v["camera"]
        if clear is None or cam.get("source") != "explicit":
            continue
        h = cam.get("eye_height_m")

        def lifted(eye, target, h=h):
            z = ground_z(*eye[:2]) if h is not None else None
            return clear([eye[0], eye[1], z + h] if z is not None else eye, target)
        share, turn = lifted(cam["eye"], cam["target"]), 0
        if share > fm.BLOCKED_MAX and v["name"] in VIEW_SHOT:
            shot = fm.shots(ctx, spec.get("purpose", "presentation"),
                            {"views": [VIEW_SHOT[v["name"]]], "lens_mm": cam["lens_mm"]}, data, lifted)[0]
            v["camera"] = {**cam, **fm.spec_view(shot)["camera"]}
            share, turn = shot["turns"][[t["turn_deg"] for t in shot["turns"]].index(shot["turn_deg"])]["blocked"], shot["turn_deg"]
        out[v["name"]] = {"blocked": share, "turn_deg": turn,
                          "warnings": ["blocked_view"] if share > fm.BLOCKED_MAX else []}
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
