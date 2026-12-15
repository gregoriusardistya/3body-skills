"""Notation, detail panels and callout anchors on a drawkit layout. Every item names its Rhino source.

In Rhino, after dk.cut_to_2d(doc, view, layers, scale=50):
    nt.annotated_pdf(doc, view, "iso5457", r"<out>.pdf", layers)
spec["style"]["font"]: installed font family. spec["notation"][view], all keys optional:
    title   drawing title (default: the view name); datum: model z shown as ±0.00 (default 0)
    levels  [{"object": n, "side": "max"|"min"} or {"z": z}]    n: object id, object name, material or layer
    dimensions [{"axis": "v"|"h", "from": [n, "min"|"mid"|"max"], "to": [n, side]}]
    details    [{"id", "size": [w, h] model units, "between": [n, n] or "center": [x, y, z],
                 "scale", "title"}]      with a scale: its own cut at 1:scale, shown in a panel beside the drawing
    callouts   [{"object": n, "text": ...}]      anchor points on the drawn object, in <out>.anchors.json
Positions follow from the objects and fixed rules; the spec holds no paper coordinates.
"""
import json
import math
from pathlib import Path

import docstd
import drawkit

ANNO = docstd.ROOT + "::ANNO"
TEXT = ANNO + "::TEXT"              # all text
SCALE_STEPS = (0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500)


class RhinoNote(drawkit.RhinoDraw):
    """The only notate code that reads the model."""
    def objects(self, layers, cut):
        g = self.rh.Geometry
        o, x, y, _ = self._frame(cut)
        flat = g.Transform.PlaneToPlane(g.Plane(o, x, y), g.Plane.WorldXY)
        every = self.rh.DocObjects.ObjectEnumeratorSettings()
        every.HiddenObjects = every.LockedObjects = every.NormalObjects = True
        out = []
        for shape, oid, path, (material, name) in self._solids(
                self.doc.Objects.GetObjectList(every), layers, g.Transform.Identity):
            b = shape.GetBoundingBox(flat)
            if b.Min.Z > (cut["depth"] if cut.get("type") in ("axonometric", "exploded") else 0) or b.Max.Z < -cut["depth"] or min(abs(b.Min.X), abs(b.Max.X)) > cut["size"][0] / 2 \
                    and b.Min.X * b.Max.X > 0:
                continue                                        # not in the cut box: must not stretch a name
            out.append({"id": str(oid), "name": name, "layer": path, "material": material,
                        "box": [b.Min.X, b.Min.Y, b.Max.X, b.Max.Y]})
        return out

    def _on(self, view, kind):
        """Rhino objects on 2D::<view>::<kind>; none when the view has no such class (a perspective has no hatch)."""
        layer = self._layer(f"{docstd.VIEWS}::{view}::{kind}")
        return [] if layer is None else list(self.doc.Objects.FindByLayer(layer) or [])

    def drawn_zones(self, view):
        """[(source id, outline [(u, v)])] of the hatches drawn in `view`, from Rhino's own hatch objects."""
        out = []
        for obj in self._on(view, "hatch"):
            hatch, oid = obj.Geometry, obj.Geometry.GetUserString(drawkit.SOURCE)
            for loop in hatch.Get3dCurves(True) or []:
                ok, poly = loop.TryGetPolyline()
                pts = list(poly) if ok else [loop.PointAtNormalizedLength(i / 24) for i in range(24)]
                out.append((oid, [(p.X, p.Y) for p in pts]))
        return out

    def hatch_objects(self, view):
        """How many hatch objects Rhino holds for `view`: the count the zones must account for."""
        return len(self._on(view, "hatch"))

    def drawn_anchor(self, view, ids, cut):
        """(id, (u, v)) on the drawn geometry of one of `ids`: a cut face first, else its longest line."""
        g, tol = self.rh.Geometry, self.doc.ModelAbsoluteTolerance
        for kind in ("cut", "silhouette", "visible", "beyond"):
            found = []
            for obj in self._on(view, kind):
                curve, oid = obj.Geometry, obj.Geometry.GetUserString(drawkit.SOURCE)    # tag() writes on geometry
                if oid not in ids:
                    continue
                points = [curve.PointAtNormalizedLength(t) for t in (0.5, 0.25, 0.75, 0.1, 0.9)]
                if kind == "cut" and curve.IsClosed:
                    c = g.AreaMassProperties.Compute(curve).Centroid
                    if curve.Contains(c, g.Plane.WorldXY, tol) == g.PointContainment.Inside:
                        points.insert(0, c)
                inside = next((p for p in points if abs(p.X) <= cut["size"][0] / 2
                               and abs(p.Y) <= cut["size"][1] / 2), None)
                if inside is not None:
                    found.append((curve.GetLength(), oid, (inside.X, inside.Y)))
            if found:
                return max(found)[1:]
        return None


def draw(port, page, sheet, mm):
    """Turn sheet["items"] into Rhino objects in the layout's page space (called by drawkit's layout)."""
    rh, g, doc = port.rh, port.rh.Geometry, port.doc
    pen = sheet["pen"]
    port.ensure_layer(ANNO, pen)
    port.ensure_layer(TEXT, pen)

    def point(p):
        return g.Point3d(p[0] * mm, p[1] * mm, 0)

    font = rh.DocObjects.Font(sheet["font"])
    if sheet["font"].lower() not in (font.FamilyName.lower(), font.QuartetName.lower()):
        raise ValueError(f"font {sheet['font']!r} is not installed. Which font should spec style.font name?")
    name = f"3B ISO {sheet['font']} 1-{sheet['scale']}"
    index = next((s.Index for s in doc.DimStyles if s.Name == name and not s.IsDeleted), -1)
    if index < 0:
        index = doc.DimStyles.Add(name)
    style = doc.DimStyles[index].Duplicate()
    for key, value in sheet["dimstyle"].items():
        setattr(style, key, value if key == "LengthResolution" else value * mm)
    style.Font, style.DimensionScale, style.LengthFactor = font, 1.0, sheet["scale"] / mm      # shows model mm
    style.ArrowType1 = style.ArrowType2 = rh.DocObjects.DimensionStyle.ArrowType.Tick
    doc.DimStyles.Modify(style, index, True)
    style = doc.DimStyles[index]
    justify = {k: getattr(g.TextJustification, "Bottom" + k.title()) for k in ("left", "center")}
    for item in sheet["items"]:
        att = rh.DocObjects.ObjectAttributes()
        att.LayerIndex = port._layer(item["layer"]).Index
        att.Space, att.ViewportId = rh.DocObjects.ActiveSpace.PageSpace, page.MainViewport.Id
        att.PlotWeightSource = rh.DocObjects.ObjectPlotWeightSource.PlotWeightFromObject
        att.PlotWeight = pen
        att.SetUserString(drawkit.SOURCE, ",".join(item["source"]))
        if item["kind"] == "text":
            text = g.TextEntity.Create(item["text"], g.Plane(point(item["at"]), g.Vector3d.ZAxis), style,
                                       False, 0, 0)
            text.TextHeight, text.Justification = item["h"] * mm, justify[item["align"]]
            doc.Objects.AddText(text, att)
            continue
        if item["kind"] == "detail":
            port.add_detail(page, item["view"], item["box"], item["scale"], mm)
            continue
        if item["kind"] == "circle":
            doc.Objects.AddCircle(g.Circle(point(item["centre"]), item["radius"] * mm), att)
            continue
        if item["kind"] == "dim":
            dim = g.LinearDimension.Create(
                g.AnnotationType.Rotated, style, g.Plane.WorldXY, g.Vector3d.XAxis, point(item["p1"]),
                point(item["p2"]), point(item["line"]), math.pi / 2 if item["axis"] == "v" else 0.0)
            doc.Objects.Add(dim, att)
            continue
        line = g.PolylineCurve([point(p) for p in item["points"]])
        doc.Objects.AddCurve(line, att)
        if item["kind"] == "fill":
            solid = port.hatch_index("Solid", None)
            for hatch in g.Hatch.Create(line, solid, 0, 1, doc.ModelAbsoluteTolerance):
                doc.Objects.AddHatch(hatch, att)


def _pick(objects, name):
    keys = (lambda o: (o["id"], o["name"]), lambda o: (o["material"],),
            lambda o: (o["layer"], o["layer"].split("::")[-1]))             # the most specific match wins
    hit = next((found for key in keys if (found := [o for o in objects if name in key(o)])), None)
    if not hit:
        raise ValueError(f"no object named {name!r} (id, name, material or layer) on the drawn layers")
    return [o["id"] for o in hit], [f(o["box"][i] for o in hit) for i, f in enumerate((min, min, max, max))]


def _unit(v):
    return [c / math.hypot(*v) for c in v]


def _axes(cut):
    """World directions of u (right) and v (up) on the cut plane, as drawkit frames it."""
    n = _unit(cut["normal"])
    up = (0, 1, 0) if abs(n[2]) > 0.999 else (0, 0, 1)
    x = _unit([up[1] * n[2] - up[2] * n[1], up[2] * n[0] - up[0] * n[2], up[0] * n[1] - up[1] * n[0]])
    return x, [n[1] * x[2] - n[2] * x[1], n[2] * x[0] - n[0] * x[2], n[0] * x[1] - n[1] * x[0]]


def _region(cut, objects, detail):
    """(u, v) on the cut plane and source ids of a detail: its centre, or where two named objects meet."""
    if "center" in detail:
        u, v = (sum((p - o) * a for p, o, a in zip(detail["center"], cut["origin"], axis)) for axis in _axes(cut))
        return (u, v), [f"cut:{detail['id']}"]
    (a, p), (b, q) = (_pick(objects, name) for name in detail["between"])
    return tuple((max(p[i], q[i]) + min(p[i + 2], q[i + 2])) / 2 for i in (0, 1)), a[:1] + b[:1]   # overlap or gap


def annotated_pdf(doc, view, frame, out=None, layers=(docstd.ROOT + "::MODEL",), scale=None, unit_mm=None):
    """drawkit.layout_pdf plus the notation of spec["notation"][view]. Writes files ONLY when `out` is set."""
    port = doc if hasattr(doc, "put_clipping_plane") else RhinoNote(doc)
    spec = drawkit._spec(port)
    cut = drawkit._cut(spec, view)
    notes = spec.get("notation", {}).get(view, {})
    font = spec.get("style", {}).get("font")
    if not font:
        raise ValueError("spec style.font is not set. Which installed font should the drawing use?")
    if notes.get("levels") and abs(cut["normal"][2]) > 0.999 * sum(c * c for c in cut["normal"]) ** 0.5:
        raise ValueError("levels need a vertical cut; this view looks straight down")
    rules = json.loads(docstd.STANDARD.read_text(encoding="utf-8"))
    look, unit = rules["notation"], unit_mm or port.unit_mm()
    objects = port.objects(list(layers), cut) if notes else []
    levels = []                                                   # (v on the cut plane, z, source ids)
    for level in notes.get("levels", []):
        if "z" in level:
            levels.append((level["z"] - cut["origin"][2], level["z"], [f"z:{level['z']}"]))
        else:
            ids, box = _pick(objects, level["object"])
            v = box[1] if level.get("side") == "min" else box[3]
            levels.append((v, v + cut["origin"][2], ids))

    dims = []                                                     # (axis, two (u, v) points, source ids)
    for d in notes.get("dimensions", []):
        axis, ends, ids = int(d["axis"] == "v"), [], []
        for name, side in (d["from"], d["to"]):
            found, box = _pick(objects, name)
            at = {"min": box[axis], "max": box[axis + 2], "mid": (box[axis] + box[axis + 2]) / 2}[side]
            point = (at, box[1]) if axis == 0 else (box[0], at)
            if any(abs(value) > size / 2 + 1e-6 for value, size in zip(point, cut["size"])):
                raise ValueError(f"dimension to {name!r} ends outside the cut window; name an object inside it")
            ends.append(point)
            ids.append(found[0])
        dims.append((d["axis"], ends, ids))
    details = [(d, *_region(cut, objects, d)) for d in notes.get("details", [])]

    callouts = [(c, _pick(objects, c["object"])[0]) for c in notes.get("callouts", [])]
    panels = {}
    for d, (u, v), _ in details:
        if "scale" in d:
            name, (x, y) = f"{view}-{d['id']}", _axes(cut)
            origin = [o + a * u + b * v for o, a, b in zip(cut["origin"], x, y)]
            drawkit.cut_setup(port, name, {**cut, "origin": origin, "size": d["size"]})
            drawkit.cut_to_2d(port, name, layers, scale=d["scale"])
            panels[d["id"]] = (name, [value * unit / d["scale"] for value in d["size"]])
    spec = drawkit._spec(port)
    anchors, panels_out, zones, ground, markers = [], [], [], {}, {}

    def compose(sheet):
        n, here, items = sheet["scale"], [f"cut:{view}"], []
        note, title = rules["text_mm"]["note"], rules["text_mm"]["view_title"][1]
        margin = rules["sheet"]["margins_mm"]["ISO_5457"]
        left, bottom, right, top = sheet["frame"] or (
            margin["left"], margin["bottom"], sheet["page"][0] - margin["right"], sheet["page"][1] - margin["top"])
        wide, high = sheet["detail"][2] - sheet["detail"][0], sheet["detail"][3] - sheet["detail"][1]
        levelled, row = look["level_mm"] if levels else 0, look["dim_row_mm"]
        nv, nh = (sum(d[0] == a for d in dims) for a in "vh")
        pad, below = levelled + row * nv, look["title_block_mm"] + row * nh
        inset, foot, gap = look["panel_pad_mm"], look["panel_title_mm"], look["panel_gap_mm"] if panels else 0
        gap = max(gap, 1.2 * (len(callouts) + 1) + 8) if panels else 0      # room between drawing and panel for the callout jogs
        column = max((size[0] + 2 * inset for _, size in panels.values()), default=0)
        tall = sum(size[1] + inset + foot + gap / 2 for _, size in panels.values())
        spare = right - left - wide - pad - gap - column
        if spare < 0 or high + below > top - bottom or tall > top - bottom - 10:
            raise ValueError("drawing, notation and panels do not fit the sheet; use a larger paper or scale number")
        x0, y0 = left + spare / 2 + pad, (bottom + top - high + below) / 2
        px, cursor = right - spare / 2 - column, top - 5
        sheet["detail"] = (x0, y0, x0 + wide, y0 + high)

        def line(source, points, kind="line"):
            items.append({"kind": kind, "source": source, "layer": ANNO, "points": points})

        def text(source, words, at, size=note, align="left"):
            items.append({"kind": "text", "source": source, "layer": TEXT, "text": words, "at": at,
                          "h": size, "align": align})

        def on_sheet(u, v):
            return [x0 + wide / 2 + u * unit / n, y0 + high / 2 + v * unit / n]

        edge, last = x0 - levelled, None
        for v, z, ids in sorted(levels):
            y = on_sheet(0, v)[1]
            if last is not None and y - last < 2 * note:
                raise ValueError(f"levels at z {z} are too close to label at 1:{n}; drop one")
            last = y
            value = round((z - notes.get("datum", 0.0)) * unit / 1000, 2)
            line(ids, [[edge, y], [x0, y]])
            line(ids, [[edge + 2, y], [edge + 0.5, y + 2], [edge + 3.5, y + 2], [edge + 2, y]], "fill")
            text(ids, "±0.00" if value == 0 else f"{value:+.2f}", [edge + 4.5, y + 0.8])
        used = {"v": 0, "h": 0}
        for axis, ends, ids in dims:
            used[axis] += 1
            p1, p2 = (on_sheet(*end) for end in ends)
            at = row * (used[axis] - 0.5)
            where = [edge - at, (p1[1] + p2[1]) / 2] if axis == "v" else [(p1[0] + p2[0]) / 2, y0 - at]
            items.append({"kind": "dim", "source": ids, "layer": TEXT, "axis": axis, "p1": p1, "p2": p2,
                          "line": where})
        radius = rules["annotation"]["detail_callout_mm"] / 2
        order = sorted(details, key=lambda d: -d[1][1] if "scale" in d[0] else 0)     # panels: highest region first
        for d, (u, v), ids in order:
            (cx, cy), (rw, rh) = on_sheet(u, v), (value * unit / n / 2 for value in d["size"])
            line(ids, [[cx - rw, cy - rh], [cx + rw, cy - rh], [cx + rw, cy + rh], [cx - rw, cy + rh],
                       [cx - rw, cy - rh]])
            items[-1]["role"] = "region"
            if d["id"] in panels:
                name, (w, h) = panels[d["id"]]
                low, own = cursor - h - inset - foot, [f"cut:{name}"]
                box = [px + inset, cursor - inset - h, px + inset + w, cursor - inset]
                items.append({"kind": "detail", "source": own, "layer": ANNO, "view": name, "box": box,
                              "scale": d["scale"]})
                line(own, [[px, low], [px + column, low], [px + column, cursor], [px, cursor], [px, low]])
                heading = d.get("title", "detail " + str(d["id"])).upper()
                text(own, f"{d['id']}   {heading}   1:{d['scale']}",
                     [px + inset, low + 3], rules["text_mm"]["label"])
                cursor = low - gap / 2
                markers[str(d["id"])] = [round(cx + rw, 3), round(cy, 3)]      # the marker is an anchor: Affinity routes its leader
            else:
                tag = [cx + rw + 3 * radius, cy + rh + radius]
                line(ids, [[cx + rw, cy + rh], [tag[0] - radius, tag[1]]])
            if d["id"] not in panels:
                items.append({"kind": "circle", "source": ids, "layer": ANNO, "centre": tag, "radius": radius})
                text(ids, str(d["id"]), [tag[0], tag[1] - title / 2], title, "center")
        base = y0 - row * nh - title - 3
        if sheet.get("perspective"):                     # no scale, so no scale bar and no SKALA text: title only
            text(here, notes.get("title", view).upper(), [x0, base], title)
        else:
            text(here, f"{notes.get('title', view).upper()}   SKALA 1:{n}", [x0, base], title)
            step = next(v for v in SCALE_STEPS if v * 1000 / n >= 10)       # one segment is at least 10 mm
            long, bar = step * 1000 / n, base - 7
            for i in range(4):
                a, b = x0 + i * long, x0 + (i + 1) * long
                line(here, [[a, bar], [b, bar], [b, bar + 1.5], [a, bar + 1.5], [a, bar]], "line" if i % 2 else "fill")
            for i, words in ((0, "0"), (2, f"{2 * step:g}"), (4, f"{4 * step:g} m")):
                text(here, words, [x0 + i * long, bar - 3.5], align="center")
        for c, ids in callouts:
            hit = port.drawn_anchor(view, ids, cut)
            if hit is None:
                raise ValueError(f"callout object {c['object']!r} is not drawn in {view}")
            o = next(o for o in objects if o["id"] == hit[0])
            anchors.append({"id": hit[0], "layer": o["layer"], "material": o["material"],
                            "point_mm": [round(value, 3) for value in on_sheet(*hit[1])], "text": c["text"]})
        for item in items:
            if item["kind"] == "detail":
                panels_out.append({"id": item["source"][0], "box": [round(v, 3) for v in item["box"]],
                                   "scale": item["scale"], "tag": item["view"].rsplit("-", 1)[-1],
                                   "anchor_mm": markers.get(item["view"].rsplit("-", 1)[-1])})
        by_id = {o["id"]: o["material"] for o in objects}
        wx0, wy0, wx1, wy1 = sheet["detail"]

        def inside(p):                                  # Rhino draws whole objects; the window shows only part
            return [round(min(max(p[0], wx0), wx1), 3), round(min(max(p[1], wy0), wy1), 3)]

        zones.extend({"id": oid, "material": by_id.get(oid), "outline_mm": [inside(on_sheet(*pt)) for pt in ring]}
                     for oid, ring in getattr(port, "drawn_zones", lambda *_: [])(view))
        if notes.get("ground"):
            ids, box = _pick(objects, notes["ground"])
            ground.update(id=ids[0], points_mm=[inside(on_sheet(box[0], box[3])), inside(on_sheet(box[2], box[3]))])
        sheet["bbox_mm"] = list(sheet["detail"])
        sheet["dashed_panels"] = [*sheet.get("dashed_panels", []),
                                 *(f"{docstd.VIEWS}::{name}::hidden" for name, _ in panels.values())]
        sheet.update(items=items, font=font, dimstyle=look["dimstyle_mm"],
                     pen=docstd._widths(spec.get("paper", docstd.DEFAULT_PAPER))[0])

    sheet = drawkit.layout_pdf(port, view, frame, out, scale, unit_mm, compose)
    if callouts or panels or sheet.get("perspective"):
        payload = {"view": view, "scale": None if sheet.get("perspective") else sheet["scale"],
                   "view_type": "perspective" if sheet.get("perspective") else "section", "sheet_mm": list(sheet["page"]),
                   "bbox_mm": sheet["bbox_mm"], "anchors": anchors,
                   "panels": panels_out, "zones": zones, "ground": ground or None,
                   "hatches": getattr(port, "hatch_objects", lambda v: len(zones))(view),
                   "panels_expected": sum("scale" in d for d in notes.get("details", []))}
        if out is None:
            port.set_text(f"3body.anchors.{view}", json.dumps(payload, ensure_ascii=False))
        else:
            path = Path(out).with_suffix(".anchors.json")
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
            sheet["anchors"] = str(path)
    return sheet


def annotate_layout(doc, view, frame, layers=(docstd.ROOT + "::MODEL",), scale=None, unit_mm=None):
    """Build an annotated Rhino Layout Tab without writing any PDF or anchors file to disk."""
    return annotated_pdf(doc, view, frame, None, layers=layers, scale=scale, unit_mm=unit_mm)
