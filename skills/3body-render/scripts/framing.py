"""Automatic shots, light and the preview ladder (S2, blueprint sections 10 and 12). Pure: no engine import.

    shots(ctx, purpose, cues, data, clear=None) -> [view]   ctx = project.resolve(); views "hero" and "aerial"
    fill(view, box, aspect=ASPECT) -> predicted span share of box in the frame (>1: larger than the frame)
    ladder(purpose, data, quality) -> output size and sampling for a preview or a final
    spec_view(view) -> render_spec view

clear(eye, target) -> blocked share 0..1 is the only engine seam (Blender BVH or Rhino rays; a fake in tests).
None means "not checked". Framing uses the SUBJECT box only; the context box only limits where the eye stands.
fill = the larger of the width and height share of the projected subject box. The distance makes
fill = 1 - 2 x mid(framing.json margin), so margin is the free share on each side of the limiting axis.
Angles: azimuth is clockwise from north; ctx north_deg is from model +Y to north, counter-clockwise.
Main facade = the long side of the subject box that faces the equator (south when the location is unknown).
The hero stands HERO_OFF degrees off its normal; the sun is sun_to_facade_deg off the normal on the other side.
A hero still blocked after the turns takes the framing.json fallback ladder at the best turn; the first step that
clears wins: raised_eye (eye_height_m in raise_eye_m), closer (closer_steps toward the 24 mm fit distance at the
first eye height), aerial (the aerial camera under the hero name). Each step is in view["fallback"]."""
import math

import render_core as rc

ASPECT = 1.5  # frame width / height
FINAL_SCALE = 4  # final width = preview width x this
TURN_STEP, TURN_MAX = 15, 60
BLOCKED_MAX = 0.25  # a view with a larger blocked share turns
HERO_OFF = 30  # hero eye angle off the main facade normal: a two-point view


def _dir(az, north):
    t = math.radians(90 + north - az)
    return math.cos(t), math.sin(t)


def _az(dx, dy, north):
    return round((90 + north - math.degrees(math.atan2(dy, dx))) % 360, 6)


def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return [v / n for v in a]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def fill(view, box, aspect=ASPECT):
    eye, tgt = view["eye"], view["target"]
    f = _sub(tgt, eye)
    if view["vertical_correction"]:
        f[2] = 0
    f = _unit(f)
    r = _unit(_cross(f, [0, 0, 1]))
    u = _cross(r, f)
    tw = rc.SENSOR_HALF_W_MM / view["lens_mm"]
    th = tw / aspect
    xs, ys = [], []
    for p in [(x, y, z) for x in (box[0], box[3]) for y in (box[1], box[4]) for z in (box[2], box[5])]:
        d = _sub(p, eye)
        depth = _dot(d, f)
        if depth <= 0.1:
            return math.inf
        xs.append(_dot(d, r) / depth / tw)
        ys.append(_dot(d, u) / depth / th - view["shift"])
    return max(max(xs) - min(xs), max(ys) - min(ys)) / 2


def _view(name, box, az, d, lens, fr, north, eh=None):
    cx, cy, zm = (box[0] + box[3]) / 2, (box[1] + box[4]) / 2, (box[2] + box[5]) / 2
    dx, dy = _dir(az, north)
    if name == "hero":
        eye, level = [cx + dx * d, cy + dy * d, box[2] + (eh or fr["eye_height_m"])], True
    else:
        p = math.radians(fr["aerial_deg"])
        eye, level = [cx + dx * d * math.cos(p), cy + dy * d * math.cos(p), zm + d * math.sin(p)], False
    v = {"name": name, "eye": [round(c, 3) for c in eye], "target": [cx, cy, zm], "lens_mm": lens,
         "vertical_correction": level, "shift": 0}
    if level:
        v["shift"] = round(rc.camera_frame(v, ASPECT)["shift_y"], 6)
    return v


def _fit(name, box, az, lens, fr, north, span):
    """Distance where fill(subject) = span (fill falls as the distance grows)."""
    lo, hi = math.hypot(box[3] - box[0], box[4] - box[1]) / 2 + 0.5, 1e5
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fill(_view(name, box, az, mid, lens, fr, north), box) > span else (lo, mid)
    return hi


def _inside(eye, site):
    return site[0] <= eye[0] <= site[3] and site[1] <= eye[1] <= site[4]


def _edge(box, site, az, north):
    """Largest distance from the subject centre along az that stays 1 m inside the site."""
    c, dv = ((box[0] + box[3]) / 2, (box[1] + box[4]) / 2), _dir(az, north)
    t = [((site[i + 3] if dv[i] > 0 else site[i]) - c[i]) / dv[i] for i in (0, 1) if abs(dv[i]) > 1e-9]
    return max(min(t) - 1, 0.5)


def _place(name, box, az, fr, north, site, span, lens, eh=None):
    d = _fit(name, box, az, lens, fr, north, span)
    v, why = _view(name, box, az, d, lens, fr, north, eh), None
    if name == "hero" and site and not _inside(v["eye"], site):
        lens = fr["lens_fallback_mm"]
        v, why = _view(name, box, az, _fit(name, box, az, lens, fr, north, span), lens, fr, north, eh), \
            f"{fr['lens_mm']} mm eye leaves the site; {lens} mm"
        if not _inside(v["eye"], site):
            v = _view(name, box, az, _edge(box, site, az, north), lens, fr, north, eh)
            why += ", eye held at the site edge"
    v["lens_fallback"] = why
    return v


def _turns():
    yield 0
    for t in range(TURN_STEP, TURN_MAX + 1, TURN_STEP):
        yield t
        yield -t


def _ladder(name, box, az, fr, north, site, span, lens, clear, d0):
    """Fallback steps at azimuth az. Return (view, steps, winning step, eye height or None)."""
    fb, steps = fr["fallback"], []

    def ok(step, v, **rec):
        steps.append({"step": step, **rec, "blocked": clear(v["eye"], v["target"])})
        return steps[-1]["blocked"] <= BLOCKED_MAX
    for h in fb["raise_eye_m"]:
        v = _place(name, box, az, fr, north, site, span, lens, h)
        if ok("raised_eye", v, eye_height_m=h):
            return v, steps, "raised_eye", h
    wide = fr["lens_fallback_mm"]
    d24 = _fit(name, box, az, wide, fr, north, span)
    if d24 >= d0 - 0.01:
        steps.append({"step": "closer", "skipped": f"the eye is at or inside the {wide} mm fit distance"})
    for k in range(1, fb["closer_steps"] + 1 if d24 < d0 - 0.01 else 1):
        d = round(d0 + (min(d24, d0) - d0) * k / fb["closer_steps"], 3)
        v = _view(name, box, az, d, wide, fr, north)
        v["lens_fallback"] = f"closer: {wide} mm at {d} m"
        if ok("closer", v, distance_m=d, azimuth_deg=round(az % 360, 3)):
            return v, steps, "closer", fr["eye_height_m"]
    v = _place("aerial", box, az, fr, north, site, span, lens)
    v["name"] = name
    ok("aerial", v)
    return v, steps, "aerial", None


def _light(fr, facade_az):
    if not fr.get("sun_elev_deg"):
        return {"kind": "overcast", "mood": "overcast"}
    return {"kind": "sun", "elevation_deg": sum(fr["sun_elev_deg"]) / 2,
            "azimuth_deg": round((facade_az - fr["sun_to_facade_deg"]) % 360, 3), "facade_azimuth_deg": facade_az}


def _facade(box, lat, north):
    """Azimuth of the long subject side's normal that faces the equator."""
    normals = [(0, 1), (0, -1)] if box[3] - box[0] >= box[4] - box[1] else [(1, 0), (-1, 0)]
    want = 0 if lat is not None and lat < 0 else 180
    return min((_az(nx, ny, north) for nx, ny in normals), key=lambda a: abs((a - want + 180) % 360 - 180))


def shots(ctx, purpose, cues, data, clear=None):
    box = ctx.get("subject_box")
    if not box:
        raise ValueError("no subject box: write the probe (rhino_export.py or one Blender render) first")
    fr = data["framing"][purpose]
    warnings = []
    north = ctx.get("north_deg")
    if north is None:
        north = 0.0
        warnings.append("north_warning")  # model +Y is taken as north
    facade = _facade(box, (ctx.get("location") or {}).get("lat"), north)
    light = _light(fr, facade)
    cb = ctx.get("context_box")
    site = [min(box[i], cb[i]) for i in range(3)] + [max(box[i], cb[i]) for i in range(3, 6)] if cb else None
    span = 1 - 2 * sum(fr["margin"]) / 2
    out = []
    for name in (cues or {}).get("views") or ("hero", "aerial"):
        lens = (cues or {}).get("lens_mm") or fr["lens_mm"]
        tried, best, az0 = [], None, facade + HERO_OFF
        for t in _turns():
            v = _place(name, box, az0 + t, fr, north, site, span, lens)
            share = clear(v["eye"], v["target"]) if clear else None
            tried.append({"turn_deg": t, "blocked": share})
            if best is None or (share or 0) < (best[1] or 0):
                best = (v, share, t)
            if share is None or share <= BLOCKED_MAX:
                break
        v, share, t = best
        steps, won, eh = [], None, fr["eye_height_m"]
        if name == "hero" and share is not None and share > BLOCKED_MAX:
            v, steps, won, eh = _ladder(name, box, az0 + t, fr, north, site, span, lens, clear,
                                        math.dist(v["eye"][:2], v["target"][:2]))
            share = steps[-1]["blocked"]
        v.update(turn_deg=t, turns=tried, light=light, warnings=list(warnings), blocked=share,
                 fallback=steps, hero_fallback=won)
        if share is not None and share > BLOCKED_MAX:
            v["warnings"].append("blocked_view")
        if won == "aerial":
            v["warnings"].append("hero_is_aerial")
        if name == "hero" and eh and site and _inside(v["eye"], site):
            v["eye_height_m"] = eh  # the engine puts the eye on the ground under it
        v["fill"] = round(fill(v, box), 4)
        v["fill_ok"] = fr["fill"][0] <= v["fill"] <= fr["fill"][1]
        out.append(v)
    return out


def ladder(purpose, data, quality):
    pre = data["framing"][purpose]["preview"]
    w = pre["width"] * (FINAL_SCALE if quality == "final" else 1)
    out = {"width": w, "height": round(w / ASPECT)}
    if quality != "final":
        out["samples"] = pre["samples"]
    return {**out, "denoise": True, "adaptive": quality == "final"}


def fill_of(cam, vertical_correction, box):
    """fill() of a spec camera (eye already on the ground), with the shift the engine gives it."""
    v = {"eye": cam["eye"], "target": cam["target"], "lens_mm": cam["lens_mm"],
         "vertical_correction": vertical_correction, "shift": 0}
    if vertical_correction:
        v["shift"] = rc.camera_frame(v, ASPECT)["shift_y"]
    return round(fill(v, box), 4)


def spec_view(view):
    cam = {"source": "explicit", "eye": view["eye"], "target": view["target"], "lens_mm": view["lens_mm"]}
    if "eye_height_m" in view:
        cam["eye_height_m"] = view["eye_height_m"]
    return {"name": view["name"], "camera": cam, "vertical_correction": view["vertical_correction"]}
