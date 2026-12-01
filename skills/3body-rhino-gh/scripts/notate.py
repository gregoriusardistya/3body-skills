"""Title with scale, graphic scale bar and level marks on a drawkit layout. Every item names its Rhino source.

In Rhino, after dk.cut_to_2d(doc, view, layers, scale=50):
    nt.annotated_pdf(doc, view, "iso5457", r"<out>.pdf", layers)
spec["style"]["font"]: installed font family. spec["notation"][view], all keys optional:
    title   drawing title (default: the view name); datum: model z shown as ±0.00 (default 0)
    levels  [{"object": id, object name, material or layer, "side": "max"|"min"} or {"z": z}]
Positions follow from the objects and fixed rules; the spec holds no paper coordinates.
"""
import json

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
            out.append({"id": str(oid), "name": name, "layer": path, "material": material,
                        "box": [b.Min.X, b.Min.Y, b.Max.X, b.Max.Y]})
        return out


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
    name = f"3B ISO {sheet['font']}"
    index = next((s.Index for s in doc.DimStyles if s.Name == name and not s.IsDeleted), -1)
    if index < 0:
        index = doc.DimStyles.Add(name)
    style = doc.DimStyles[index].Duplicate()
    style.Font, style.DimensionScale = font, 1.0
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
    return [o["id"] for o in hit], min(o["box"][1] for o in hit), max(o["box"][3] for o in hit)


def annotated_pdf(doc, view, frame, out, layers=(docstd.ROOT + "::MODEL",), scale=None, unit_mm=None):
    """drawkit.layout_pdf plus title, scale bar and level marks. Returns the sheet with its items."""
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
    objects = port.objects(list(layers), cut) if notes.get("levels") else []
    levels = []                                                   # (v on the cut plane, z, source ids)
    for level in notes.get("levels", []):
        if "z" in level:
            levels.append((level["z"] - cut["origin"][2], level["z"], [f"z:{level['z']}"]))
        else:
            ids, low, high = _pick(objects, level["object"])
            v = low if level.get("side") == "min" else high
            levels.append((v, v + cut["origin"][2], ids))

    def compose(sheet):
        n, here, items = sheet["scale"], [f"cut:{view}"], []
        note, title = rules["text_mm"]["note"], rules["text_mm"]["view_title"][1]
        margin = rules["sheet"]["margins_mm"]["ISO_5457"]
        left, bottom, right, top = sheet["frame"] or (
            margin["left"], margin["bottom"], sheet["page"][0] - margin["right"], sheet["page"][1] - margin["top"])
        wide, high = sheet["detail"][2] - sheet["detail"][0], sheet["detail"][3] - sheet["detail"][1]
        pad, below = look["level_mm"] if levels else 0, look["title_block_mm"]
        if wide + pad > right - left or high + below > top - bottom:
            raise ValueError("drawing and notation do not fit the sheet; use a larger paper or scale number")
        x0, y0 = (left + right - wide + pad) / 2, (bottom + top - high + below) / 2
        sheet["detail"] = (x0, y0, x0 + wide, y0 + high)

        def line(source, points, kind="line"):
            items.append({"kind": kind, "source": source, "layer": ANNO, "points": points})

        def text(source, words, at, size=note, align="left"):
            items.append({"kind": "text", "source": source, "layer": TEXT, "text": words, "at": at,
                          "h": size, "align": align})

        edge, last = x0 - pad, None
        for v, z, ids in sorted(levels):
            y = y0 + high / 2 + v * unit / n
            if last is not None and y - last < 2 * note:
                raise ValueError(f"levels at z {z} are too close to label at 1:{n}; drop one")
            last = y
            value = round((z - notes.get("datum", 0.0)) * unit / 1000, 2)
            line(ids, [[edge, y], [x0, y]])
            line(ids, [[edge + 2, y], [edge + 0.5, y + 2], [edge + 3.5, y + 2], [edge + 2, y]], "fill")
            text(ids, "±0.00" if value == 0 else f"{value:+.2f}", [edge + 4.5, y + 0.8])
        base = y0 - title - 3
        text(here, f"{notes.get('title', view).upper()}   SKALA 1:{n}", [x0, base], title)
        step = next(v for v in SCALE_STEPS if v * 1000 / n >= 10)       # one segment is at least 10 mm
        long, bar = step * 1000 / n, base - 7
        for i in range(4):
            a, b = x0 + i * long, x0 + (i + 1) * long
            line(here, [[a, bar], [b, bar], [b, bar + 1.5], [a, bar + 1.5], [a, bar]], "line" if i % 2 else "fill")
        for i, words in ((0, "0"), (2, f"{2 * step:g}"), (4, f"{4 * step:g} m")):
            text(here, words, [x0 + i * long, bar - 3.5], align="center")
        sheet.update(items=items, font=font, pen=docstd._widths(spec.get("paper", docstd.DEFAULT_PAPER))[0])

    return drawkit.layout_pdf(port, view, frame, out, scale, unit_mm, compose)
