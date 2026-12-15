"""3BODY section, plan and elevation drawing out of Rhino: named cut -> section styles -> 2D linework and hatches -> layout PDF.

In Rhino (mcp run_python, after docstd.doc_setup; one call per step):
    dk.cut_setup(doc, "detail-a", {"origin": [0, 5, 3], "normal": [0, -1, 0], "size": [8, 6], "depth": 2})
    dk.section_styles(doc, {"Walls": {"pattern": "CONC", "pat": "beton.pat", "scale": 0.2}})
    dk.cut_to_2d(doc, "detail-a", ["Walls"], scale=50)
    dk.layout_pdf(doc, "detail-a", "iso5457", r"<out>.pdf")
then, outside Rhino: uv run --with pikepdf python pdf_dash.py <out>.pdf   (hidden lines get their dash style)
Axonometric: type "axonometric" with "preset" (standard.json axo_presets) or "azimuth" + "elevation", origin = target
point, size = window, depth, optional "clip" {origin, normal} (cutaway; the normal points to the removed side).
Exploded: type "exploded" plus "explode": {"axis": "x", "gap": 2500, "groups": [{"layers": [...], "names": [...], "offset": "auto"}]}
("auto" stacks the parts by their Rhino boxes; a group without names takes the rest; or give a number per group). The offsets move
temporary copies only; dashed link lines join each part to its original place. Run pdf_dash.py twice (--layer hidden, --layer link).
Perspective: type "perspective" with "camera" {"named_view"} or {"location", "target", "lens_mm"} (x, y get the 1.6 m eye height); window, normal and far clip
follow from the camera; pens by distance band (standard.json perspective); no scale. Spec "alternatives" + cut "alternative" (default first in spec alternatives): one per view.
Layers that hold the same geometry (design alternatives) are refused: draw one alternative per view.
Cut field "type" (standard.json view_types): section (default), plan (give "level"; the plane sits at level + cut
height and looks down) or elevation (no cut: only visible and beyond lines). Same classes, hatches and notation.
normal points to the viewer; size and depth are model units. Patterns come from the .pat files under
spec assets.root; the root "builtin" is the user's choice of Rhino's own patterns.
Line classes (standard.json section_lines, pens by scale): cut, visible, beyond (deeper than cut["beyond"],
model units), hidden (cut["hidden"] true; dashed), hatch. Materials: spec["materials"] maps a Rhino material
name, object name or layer to a class of standard.json section_hatches (.pat under assets.root) or to its own
{"pat", "pattern", "paper_unit_mm"}; unmapped solids keep their layer's section style.
2D lines: HiddenLineDrawing (RhinoCommon Make2D) plus plane intersections, no commands or dialogs.
"""
import json
import math

import docstd
import drawkit_persp
from drawkit_rhino import GEN, SOURCE, RhinoDraw, _cut, _port, _spec          # noqa: F401  (re-exported)
from drawkit_style import PLUGIN, _material_styles, _pattern_file, section_styles   # noqa: F401

PAPERS = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}  # ISO 216
SCALES = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000)     # ISO 5455 reductions
CLASSES = ("cut", "visible", "beyond", "hidden", "hatch")
ASK_FRAME = "sheet.frame must be set by the user. Which frame: iso5457, office or none?"


def _view_rules(cut):
    """standard.json view_types entry of the cut's spec field "type" (default "section")."""
    types = json.loads(docstd.STANDARD.read_text(encoding="utf-8"))["view_types"]
    kind = cut.get("type", "section")
    if kind not in types:
        raise ValueError(f"unknown view type {kind!r}; known: {', '.join(sorted(types))}")
    return types[kind]


def _camera(plane, standard):
    """Viewer direction of an axonometric from a preset (standard.json axo_presets) or azimuth and elevation."""
    presets = {k: v for k, v in standard["axo_presets"].items() if k != "basis"}
    if "preset" in plane:
        if plane["preset"] not in presets:
            raise ValueError(f"unknown camera preset {plane['preset']!r}; known: {', '.join(presets)}")
        angles = presets[plane["preset"]]
    elif "azimuth" in plane and "elevation" in plane:
        angles = plane
    else:
        raise ValueError("an axonometric needs a preset or azimuth and elevation")
    a, e = math.radians(angles["azimuth"]), math.radians(angles["elevation"])
    return [math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)]


def _check_view(plane, rules):
    """Spec checks of the view-type fields: explode (axis, groups) and clip (a plane with a normal)."""
    if rules.get("explode"):
        ex = plane.get("explode", {})
        if ex.get("axis") not in ("x", "y", "z"):
            raise ValueError('explode needs "axis": x, y or z')
        if not ex.get("groups"):
            raise ValueError('explode needs "groups": a list of {layers, offset}')
        for g in ex["groups"]:
            if not g.get("layers"):
                raise ValueError("each explode group needs layers")
            if "names" in g and not (isinstance(g["names"], list) and g["names"]):
                raise ValueError("explode group names must be a list of object names")
            if g.get("offset") != "auto" and not isinstance(g.get("offset"), (int, float)):
                raise ValueError('each explode group needs an offset in model units (0 keeps it in place) or "auto"')
        auto = [g.get("offset") == "auto" for g in ex["groups"]]
        if any(auto) and not all(auto):
            raise ValueError('explode: use "auto" for every group or for none')
        if any(auto) and not (isinstance(ex.get("gap"), (int, float)) and ex["gap"] > 0):
            raise ValueError('explode "auto" needs "gap": a positive distance in model units')
    if "clip" in plane and not any(plane["clip"].get("normal", [])):
        raise ValueError("clip needs an origin and a non-zero normal")


def cut_setup(doc, name, plane):
    """Add (or move) the named clipping plane on 3BODY::CUT and record it in spec["cuts"]."""
    port = _port(doc)
    spec = _spec(port)
    if not name.strip() or "::" in name:
        raise ValueError('a cut name must be non-empty and without "::"')
    rules = _view_rules(plane)
    if "cut_height_mm" in rules:                                # plan: the plane sits above the level, looks down
        if "level" not in plane:
            raise ValueError('a plan needs "level": the floor level in model units')
        plane = {**plane, "normal": rules["normal"],
                 "origin": [*plane["origin"][:2], plane["level"] + rules["cut_height_mm"] / port.unit_mm()]}
    if rules.get("no_scale"):                                   # perspective: window, normal and far clip from the camera
        standard = json.loads(docstd.STANDARD.read_text(encoding="utf-8"))
        plane = {**plane, **drawkit_persp.frame(drawkit_persp.camera(plane, standard["perspective"], port),
                                                standard["perspective"], plane)}
        drawkit_persp.check_alternative(spec, plane, [], standard["alternative_default"])
    if rules.get("camera"):                                     # axonometric and exploded: the camera replaces the normal
        standard = json.loads(docstd.STANDARD.read_text(encoding="utf-8"))
        plane = {**plane, "normal": _camera(plane, standard)}
    _check_view(plane, rules)
    if not any(plane["normal"]) or min(*plane["size"], plane["depth"]) <= 0:
        raise ValueError("a cut needs a non-zero normal and a positive size and depth")
    port.put_clipping_plane(name, plane, docstd.ROOT + "::CUT")
    spec.setdefault("cuts", {})[name] = plane
    docstd.store_spec(port, spec)


def _view_slot(spec, view, cut, port):
    """Non-overlapping Model Space slot [x, y] for `view`; first drawn view gets [0.0, 0.0]."""
    slots = spec.get("view_slots", {})
    if view in slots:
        return list(slots[view])
    drawn_layers = port.layer_names()
    prior = [
        v for v in spec.get("cuts", {})
        if v != view and (
            v in spec.get("line_scales", {})
            or v in slots
            or f"{docstd.VIEWS}::{v}::cut" in drawn_layers
            or f"{docstd.VIEWS}::{v}::silhouette" in drawn_layers
            or f"{docstd.VIEWS}::{v}::visible" in drawn_layers
        )
    ]
    if not prior:
        return [0.0, 0.0]
    cuts = spec.get("cuts", {})
    right = 0.0
    for v in prior:
        sx = slots[v][0] if v in slots else 0.0
        w = cuts[v]["size"][0] if v in cuts else cut["size"][0]
        right = max(right, sx + w * 1.2)
    return [round(right, 3), 0.0]


def cut_to_2d(doc, view, layers=(docstd.ROOT + "::MODEL",), scale=50):
    """Draw the cut named `view` onto 2D::<view>::<line class> with the pens of 1:`scale`.
    Returns the count per class and the layers of cut solids left without a hatch."""
    port = _port(doc)
    spec = _spec(port)
    cut = _cut(spec, view)
    rules = _view_rules(cut)
    standard = json.loads(docstd.STANDARD.read_text(encoding="utf-8"))
    flat = rules.get("no_scale")                            # perspective: pens by distance band, no scale
    pens = standard["perspective"]["pens_mm"] if flat else standard["section_lines"]["pens_mm_by_scale"].get(str(scale))
    if pens is None:
        raise ValueError(f"no pens for 1:{scale} in {docstd.STANDARD.name} section_lines")
    drawkit_persp.check_alternative(spec, cut, layers, standard["alternative_default"])
    kinds = ["silhouette", "near", "mid", "far"] if flat else [*CLASSES, *(["silhouette"] if rules.get("silhouette") else []), *(["link"] if rules.get("explode") else [])]
    found, solids, occluded = {k: [] for k in kinds}, {}, {}
    beyond = cut.get("beyond")
    origin = {}
    temp = port.explode(cut["explode"]["groups"], cut["explode"]["axis"], cut["explode"].get("gap")) if rules.get("explode") else None
    try:                                                    # exploded: only temporary copies move, never the model
        items = port.section(temp or list(layers), cut)
    finally:
        if temp:
            port.discard_temp()
    for item in items:
        key = (item["layer"], item["source"])
        if "object" in item:
            origin[key] = item["object"]
            port.tag(item["curve"], item["object"])
        if item["kind"] == "link":
            found["link"].append(item["curve"])
        elif item["kind"] == "cut":
            if not rules["cut"] and not cut.get("clip"):
                continue                                    # no cut: no outline and no hatch (a clip draws its outline)
            found["cut"].append(item["curve"])
            if rules["cut"]:
                solids.setdefault(key, []).append(item)
        elif item.get("hidden"):
            if not cut.get("hidden") or flat:
                continue                                    # Rhino reports hidden edges even when none were asked for
            occluded.setdefault(key, []).append(item["curve"])
        else:
            far = beyond is not None and item["depth"] > beyond
            if flat:
                kind = "silhouette" if item.get("silhouette") else drawkit_persp.band(
                    item["depth"], math.dist(cut["camera"]["location"], cut["camera"]["target"]), standard["perspective"])
                found[kind].append(item["curve"])
            elif item.get("silhouette") and "silhouette" in found and not far:
                found["silhouette"].append(item["curve"])
            else:
                found["beyond" if far else "visible"].append(item["curve"])
    def traced(key, shapes):                                # joins and hatches are new geometry: tag again
        for shape in shapes if key in origin else []:
            port.tag(shape, origin[key])
        return shapes

    for key, curves in occluded.items():                    # one dashed path per line, not loose pieces
        found["hidden"] += traced(key, port.join(curves))
    mapped = _material_styles(port, spec, solids, standard["section_hatches"], scale)
    unstyled = set()
    for key, items in solids.items():                       # per solid, so touching solids do not cancel
        style = mapped.get(key) or port.section_style(key[0])
        if style is None:
            unstyled.add(key[0])
        else:
            found["hatch"] += traced(key, port.hatches([i["curve"] for i in items], style))
    base = f"{docstd.VIEWS}::{view}"
    port.ensure_layer(base, docstd._widths(spec.get("paper", docstd.DEFAULT_PAPER))[docstd.TIERS[docstd.VIEWS]])
    if base + "::edge" in port.layer_names():               # the single line class of earlier versions
        port.replace(base + "::edge", [])
    slot = _view_slot(spec, view, cut, port)
    if any(slot) and hasattr(port, "translate_items"):
        for kind in kinds:
            port.translate_items(found[kind], slot)
    pen_of = {} if flat else {"silhouette": "cut", "link": "hatch"}         # heavy outline; thinnest pen for the links
    for kind in kinds:
        port.ensure_layer(f"{base}::{kind}", pens[pen_of.get(kind, kind)])
        port.replace(f"{base}::{kind}", found[kind])
    for kind in (*(["hidden"] if "hidden" in found else []), *(["link"] if "link" in found else [])):
        port.set_dashed(f"{base}::{kind}", standard["section_lines"]["hidden_dash_mm"])
    if view not in port.named_views():
        port.add_named_view(view)
    spec["views"] = list(dict.fromkeys([*spec.get("views", []), view]))
    if any(slot):
        spec.setdefault("view_slots", {})[view] = slot
    if scale is not None:
        spec.setdefault("line_scales", {})[view] = scale
    docstd.store_spec(port, spec)
    return {**{k: len(v) for k, v in found.items()}, "unstyled": sorted(unstyled)}


def place_raster_underlay(doc, view, image_path, size=None):
    """Place a raster/background underlay image on 3BODY::2D::<view>::raster in `view`'s Model Space slot."""
    port = _port(doc)
    spec = _spec(port)
    cut = _cut(spec, view)
    slot = spec.get("view_slots", {}).get(view, [0.0, 0.0])
    w, h = size or cut["size"]
    layer = f"{docstd.VIEWS}::{view}::raster"
    port.ensure_layer(layer, docstd._widths(spec.get("paper", docstd.DEFAULT_PAPER))[0])
    port.add_picture_frame(str(image_path), layer, slot, w, h)
    return {"layer": layer, "slot_origin": slot, "size": [w, h], "path": str(image_path)}


def layout_pdf(doc, view, frame, out=None, scale=None, unit_mm=None, compose=None):
    """Layout with one detail of 2D::<view> at an ISO 5455 scale; exports PDF only when `out` is set."""
    if frame not in ("iso5457", "office", "none"):
        raise ValueError(ASK_FRAME)
    port = _port(doc)
    spec = _spec(port)
    cut = _cut(spec, view)
    scale = scale or spec.get("line_scales", {}).get(view)      # the scale the pens were chosen for
    sheet_rules = json.loads(docstd.STANDARD.read_text(encoding="utf-8"))["sheet"]
    width, height = PAPERS[spec.get("paper", docstd.DEFAULT_PAPER)]
    if spec.get("orientation", "landscape") == "portrait":
        width, height = height, width
    m = sheet_rules["margins_mm"][sheet_rules["frame_margins"][frame]]
    box = (m["left"], m["bottom"], width - m["right"], height - m["top"])
    size = [v * (unit_mm or port.unit_mm()) for v in cut["size"]]
    fits = [n for n in ([scale] if scale else SCALES)
            if size[0] / n <= box[2] - box[0] and size[1] / n <= box[3] - box[1] - 16]
    if not fits:
        raise ValueError(f"the {cut['size']} cut does not fit {width}x{height} mm at 1:{scale or SCALES[-1]}")
    n = fits[0]
    left, bottom = (box[0] + box[2] - size[0] / n) / 2, (box[1] + box[3] - size[1] / n) / 2
    slot = spec.get("view_slots", {}).get(view, [0.0, 0.0])
    sheet = {"view": view, "page": (width, height), "scale": n, "frame": None if frame == "none" else box,
             "detail": (left, bottom, left + size[0] / n, bottom + size[1] / n),
             "dashed": f"{docstd.VIEWS}::{view}::hidden",
             "frame_line": sheet_rules["frame_line_mm"], "label": f"{view.upper()}   1:{n}",
             "out": None if out is None else str(out)}
    if any(slot):
        sheet["slot_origin"] = slot
    if _view_rules(cut).get("no_scale"):
        sheet.update(perspective=True, label=view.upper())          # a perspective has no scale to print
    if _view_rules(cut).get("explode"):
        sheet["dashed_panels"] = [f"{docstd.VIEWS}::{view}::link"]     # the link layer is dashed in the PDF too
    if compose:
        compose(sheet)                          # notate.py: moves the detail and adds sheet["items"]
    port.layout(sheet)
    spec["sheet"] = {**spec.get("sheet", {}), "frame": frame}
    docstd.store_spec(port, spec)
    return sheet


def build_layout(doc, view, frame, scale=None, unit_mm=None, compose=None):
    """Build a Rhino Layout Tab for 2D::<view> without writing any PDF file."""
    return layout_pdf(doc, view, frame, None, scale=scale, unit_mm=unit_mm, compose=compose)
