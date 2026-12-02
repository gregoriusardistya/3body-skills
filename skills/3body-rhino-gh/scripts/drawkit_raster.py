"""Raster passes that sit exactly under the drawkit vector linework (R6). Same camera, same paper window.

    import drawkit_raster as dr, drawkit_raster_rhino
    out = dr.render_passes(drawkit_raster_rhino.RhinoRaster(doc), cut, spec, window_mm, r"<stem>", scale=50)   # in Rhino
    handoff.build(anchors, pdf, spec, raster=out)                    # raster_passes + sun go into handoff.json

Passes, pixel density and sun fallback are data: standard.json "raster". One PNG with alpha per pass:
shadow (Rhino sun), ao_or_shade, depth, mask_<class> (flat white on black per section_hatches class named in
spec materials). Pure maths here (camera, project, to_px, registration_error, alpha merge); Rhino only in drawkit_raster_rhino.
"""
import datetime
import json
import math

import docstd


def rules():
    return json.loads(docstd.STANDARD.read_text(encoding="utf-8"))["raster"]


def _unit(v):
    n = math.sqrt(sum(a * a for a in v))
    return [a / n for a in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def camera(cut, unit_mm, window, scale=None):
    """Camera of a cut (cut_setup fields): the same frame as drawkit. Width and height are model units at the target.
    Plan and section start at the cut plane (near plane = cut); the other views start in front of the model."""
    n = _unit(cut["normal"])
    up = [0, 1, 0] if abs(n[2]) > 0.999 else [0, 0, 1]
    w, h = cut["size"]
    mm_w, mm_h = window[2] - window[0], window[3] - window[1]
    if scale and abs(w * unit_mm / scale - mm_w) > 0.5:
        raise ValueError("the paper window is %.1f mm wide but the cut gives %.1f mm at 1:%s" % (mm_w, w * unit_mm / scale, scale))
    if abs(w / h - mm_w / mm_h) > 0.01 * w / h:
        raise ValueError("the paper window and the cut size have different proportions")
    o = list(cut["origin"])
    std = json.loads(docstd.STANDARD.read_text(encoding="utf-8"))["view_types"][cut.get("type", "section")]
    cam = {"kind": "parallel", "up": up, "width": w, "height": h, "target": o, "location": o, "near": 0.0, "far": cut["depth"]}
    if std.get("no_scale"):
        c = cut["camera"]
        dist = math.dist(c["location"], c["target"])
        cam.update(kind="perspective", location=list(c["location"]), target=list(c["target"]), lens_mm=c["lens_mm"],
                   near=0.05 * dist, far=cut["depth"])
    elif std.get("cut"):
        cam["target"] = [a - b * cut["depth"] for a, b in zip(o, n)]
    else:
        cam["location"] = [a + b * cut["depth"] for a, b in zip(o, n)]
        cam["far"] = 2 * cut["depth"]
    return cam


def px_size(window, ppm):
    return [round((window[2] - window[0]) * ppm), round((window[3] - window[1]) * ppm)]


def corners_mm(window):
    x0, y0, x1, y1 = window
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def project(p, cam, window):
    """Paper mm of a model point, as the vector drawing places it inside the window."""
    fwd = _unit([b - a for a, b in zip(cam["location"], cam["target"])])
    right = _unit(_cross(fwd, cam["up"]))
    upv = _cross(right, fwd)
    v = [a - b for a, b in zip(p, cam["location"])]
    k = 1.0
    if cam["kind"] == "perspective":
        k = math.dist(cam["location"], cam["target"]) / sum(a * b for a, b in zip(v, fwd))
    x, y = sum(a * b for a, b in zip(v, right)) * k, sum(a * b for a, b in zip(v, upv)) * k
    cx, cy = (window[0] + window[2]) / 2, (window[1] + window[3]) / 2
    return [cx + x / cam["width"] * (window[2] - window[0]), cy + y / cam["height"] * (window[3] - window[1])]


def to_px(mm, window, ppm):
    """Pixel of a paper point: x from the left edge, y from the top edge (PNG order)."""
    return [(mm[0] - window[0]) * ppm, (window[3] - mm[1]) * ppm]


def registration_error(cam, px, window, ppm, points, got):
    """Largest pixel distance between where the pass shows the points and where the vector drawing puts them."""
    if any(abs(a - b) > 1 for a, b in zip(px, px_size(window, ppm))):
        raise ValueError("pass pixel size %s is not the window at %s px/mm" % (px, ppm))
    return max(max(abs(g[0] - w[0]), abs(g[1] - w[1]))
               for g, w in ((g, to_px(project(p, cam, window), window, ppm)) for p, g in zip(points, got)))


def setup_sun(port, spec, r):
    """Rhino sun from the document's earth location and the spec date and time. No location: assumed, and said so."""
    a, s = r["sun_assumed"], spec.get("sun", {})
    loc = port.sun_location()
    lat, lon = loc if loc else (a["lat"], a["lon"])
    date, time = s.get("date", a["date"]), s.get("time", a["time"])
    when = datetime.datetime.strptime(date + " " + time, "%Y-%m-%d %H:%M")
    offset = s.get("utc_offset_h", a["utc_offset_h"])
    port.set_sun(when, lat, lon, offset)
    return {"source": "document" if loc else "assumed", "date": date, "time": time, "lat": lat, "lon": lon,
            "utc_offset_h": offset}


def _classes(spec):
    m = spec.get("materials", {})
    out = {}
    for key, entry in m.items():
        out.setdefault(entry if isinstance(entry, str) else key, []).append(key)
    return out


def render_passes(port, cut, spec, window, stem, scale=None, ppm=None):
    """One PNG per pass at `ppm` px per paper mm. Returns {passes, sun, px_per_mm, camera} for handoff.build."""
    r = rules()
    ppm = ppm or r["px_per_mm"]
    cam, px = camera(cut, port.unit_mm(), window, scale), px_size(window, ppm)
    jobs = [(n, c, None) for n, c in r["passes"].items() if not c.get("per_material")]
    jobs += [("mask_" + cls, r["passes"]["mask"], keys) for cls, keys in sorted(_classes(spec).items())]
    sun = setup_sun(port, spec, r) if any(c.get("sun") for _, c, _ in jobs) else None
    done = []
    try:
        for name, cfg, keys in jobs:
            path = "%s-%s.png" % (stem, name)
            port.capture(cam, px, cfg, path, None if keys is None else port.materials_of(keys))
            done.append({"name": name, "path": path, "px": px, "px_per_mm": ppm, "corners_mm": corners_mm(window),
                         "source": "rhino"})
    finally:
        getattr(port, "restore_sun", lambda: None)()
    return {"passes": done, "sun": sun, "px_per_mm": ppm, "camera": cam}


def merge_alpha(on_white, on_black):
    """BGRA bytes of one frame drawn on white and on black -> BGRA with true alpha (exact, also for soft shadows).
    A pixel c over background b is c*a + b*(1-a), so the two frames differ by 255*(1-a) in every channel."""
    out = bytearray(len(on_white))
    for i in range(0, len(out), 4):
        a = 255 - (sum(on_white[i:i + 3]) - sum(on_black[i:i + 3])) // 3
        a = min(255, max(0, a))
        out[i + 3] = a
        if a:
            out[i:i + 3] = (min(255, k * 255 // a) for k in on_black[i:i + 3])
    return bytes(out)


def with_alpha(gray, cover):
    """Depth frame: the grey of the z-buffer under the alpha of a coverage frame (both BGRA, same size)."""
    out = bytearray(gray)
    out[3::4] = cover[3::4]
    return bytes(out)
