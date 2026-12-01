"""3BODY section drawing out of Rhino: named cut -> section styles -> 2D linework and hatches -> layout PDF.

In Rhino (mcp run_python, after docstd.doc_setup; one call per step):
    dk.cut_setup(doc, "detail-a", {"origin": [0, 5, 3], "normal": [0, -1, 0], "size": [8, 6], "depth": 2})
    dk.section_styles(doc, {"Walls": {"pattern": "CONC", "pat": "beton.pat", "scale": 0.2}})
    dk.cut_to_2d(doc, "detail-a", ["Walls"], scale=50)
    dk.layout_pdf(doc, "detail-a", "iso5457", r"<out>.pdf")
then, outside Rhino: uv run --with pikepdf python pdf_dash.py <out>.pdf   (hidden lines get their dash style)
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
import sys
from pathlib import Path

import docstd

PLUGIN = Path(__file__).resolve().parents[3]
PAPERS = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}  # ISO 216
SCALES = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000)     # ISO 5455 reductions
GEN = "3body.gen"
SOURCE = "3body.source"             # on each drawn geometry: the id of the model object it comes from
CLASSES = ("cut", "visible", "beyond", "hidden", "hatch")
ASK_FRAME = "sheet.frame must be set by the user. Which frame: iso5457, office or none?"


class RhinoDraw(docstd.RhinoPort):
    """The only drawkit code that touches RhinoCommon."""
    def put_clipping_plane(self, name, cut, layer):
        import System
        from System.Collections.Generic import List
        self._model_view()
        g, table = self.rh.Geometry, self.doc.Objects
        for old in list(table.FindByLayer(self._layer(layer)) or []):
            if old.Attributes.Name == name:
                table.Delete(old, True)
        o, x, y, n = self._frame(cut)
        w, h = cut["size"]
        att = self.rh.DocObjects.ObjectAttributes()
        att.Name, att.LayerIndex = name, self._layer(layer).Index
        # Rhino keeps the arrow side of a clipping plane, so the arrow points away from the viewer.
        plane = g.Plane(o - x * (w / 2) + y * (h / 2), x, -y)
        nobody = List[System.Guid]([System.Guid.NewGuid()])     # clips no viewport until the user picks one
        if table.AddClippingPlane(plane, w, h, nobody, att) == System.Guid.Empty:
            raise RuntimeError(f"Rhino refused clipping plane {name}")

    def _model_view(self):
        """Rhino puts new objects on the active layout, whatever their attributes say."""
        if isinstance(self.doc.Views.ActiveView, self.rh.Display.RhinoPageView):
            self.doc.Views.ActiveView = list(self.doc.Views.GetViewList(True, False))[0]

    def _frame(self, cut):
        g = self.rh.Geometry
        o, n = g.Point3d(*cut["origin"]), g.Vector3d(*cut["normal"])
        n.Unitize()
        up = g.Vector3d.YAxis if abs(n.Z) > 0.999 else g.Vector3d.ZAxis
        x = g.Vector3d.CrossProduct(up, n)
        x.Unitize()
        return o, x, g.Vector3d.CrossProduct(n, x), n

    def hatch_index(self, pattern, pat):
        kind, table = self.rh.DocObjects.HatchPattern, self.doc.HatchPatterns
        if pat is None:
            name, found = pattern, getattr(kind.Defaults, pattern, None)
        else:
            name = f"{pattern} [{Path(pat).stem}]"              # never shadowed by a same-named pattern
            found = next((p for p in kind.ReadFromFile(pat, True) or [] if p.Name.lower() == pattern.lower()), None)
        if found is None:
            raise ValueError(f"no hatch pattern {pattern!r} in {pat or 'Rhino defaults'}")
        for p in table:
            if p.Name == name and not p.IsDeleted:
                return p.Index
        found.Name = name
        return table.Add(found)

    def set_section_style(self, layer, style):
        target = self._layer(layer)
        if target is None:
            raise ValueError(f"no layer {layer}")
        section = self.rh.DocObjects.SectionStyle()
        section.HatchIndex, section.HatchScale = style["hatch"], style["scale"]
        section.HatchRotationRadians = math.radians(style["rotation"])
        section.BoundaryVisible, section.BoundaryWidthScale = True, style["boundary"]
        target.SetCustomSectionStyle(section)

    def section_style(self, layer):
        s = self._layer(layer).GetCustomSectionStyle()
        return None if s is None else {"hatch": s.HatchIndex, "scale": s.HatchScale,
                                       "rotation": math.degrees(s.HatchRotationRadians)}

    def unit_mm(self):
        return self.rh.RhinoMath.UnitScale(self.doc.ModelUnitSystem, self.rh.UnitSystem.Millimeters)

    def _solids(self, objects, layers, xform, inside=False):
        """(geometry in world coordinates, id, layer path, [material name, object name]); walks into blocks."""
        g = self.rh.Geometry
        for obj in objects:
            if obj is None or obj.IsHidden:
                continue
            path = self.doc.Layers[obj.Attributes.LayerIndex].FullPath
            wanted = inside or any(path == p or path.startswith(p + "::") for p in layers)
            if isinstance(obj, self.rh.DocObjects.InstanceObject):
                yield from self._solids(obj.InstanceDefinition.GetObjects(), layers,
                                        xform * obj.InstanceXform, wanted)
            elif wanted and isinstance(obj.Geometry, (g.Brep, g.Extrusion, g.Mesh)):
                shape = obj.Geometry.Duplicate()
                shape.Transform(xform)
                material = obj.GetMaterial(True)
                yield shape, obj.Id, path, [material.Name if material else None, obj.Attributes.Name]

    def section(self, layers, cut):
        g, tol = self.rh.Geometry, self.doc.ModelAbsoluteTolerance
        o, x, y, n = self._frame(cut)
        w, h, depth = *cut["size"], cut["depth"]
        box = g.BoundingBox([o + x * (i * w / 2) + y * (j * h / 2) - n * k
                             for i in (-1, 1) for j in (-1, 1) for k in (0, depth)])
        view = self.rh.DocObjects.ViewportInfo()
        view.ChangeToParallelProjection(True)
        far = 10 * (box.Diagonal.Length + depth)
        view.SetCameraLocation(o + n * far)
        view.SetCameraDirection(-n * far)
        view.SetCameraUp(y)
        view.TargetPoint = o
        view.SetFrustum(-w / 2, w / 2, -h / 2, h / 2, far / 2, far * 2)
        hidden = g.HiddenLineDrawingParameters()
        hidden.AbsoluteTolerance, hidden.Flatten = tol, False     # keeps each segment's view depth
        hidden.IncludeHiddenCurves = bool(cut.get("hidden"))
        hidden.SetViewport(view)
        hidden.AddClippingPlane(g.Plane(o, n))                  # removes the viewer's side
        hidden.AddClippingPlane(g.Plane(o - n * depth, -n))     # and everything past the depth
        flat = g.Transform.PlaneToPlane(g.Plane(o, x, y), g.Plane.WorldXY)
        out, layer_of, cut_plane = [], {}, g.Plane(o, n)
        every = self.rh.DocObjects.ObjectEnumeratorSettings()   # the named layers may be switched off
        every.HiddenObjects = every.LockedObjects = every.NormalObjects = True
        for shape, oid, path, names in self._solids(self.doc.Objects.GetObjectList(every), layers, g.Transform.Identity):
            b = shape.GetBoundingBox(True)
            if not g.BoundingBox.Intersection(box, b).IsValid or not hidden.AddGeometry(shape, str(len(layer_of))):
                continue
            key = str(len(layer_of))
            layer_of[key] = (path, str(oid))
            if isinstance(shape, g.Mesh):
                lines = [p.ToNurbsCurve() for p in g.Intersect.Intersection.MeshPlane(shape, cut_plane) or []]
            else:
                brep = shape if isinstance(shape, g.Brep) else shape.ToBrep()
                lines = list(g.Intersect.Intersection.BrepPlane(brep, cut_plane, tol)[1] or [])
            for curve in g.Curve.JoinCurves(lines, tol * 10) if lines else []:
                curve.Transform(flat)
                out.append({"kind": "cut", "curve": curve, "source": key, "layer": path, "names": names,
                            "object": str(oid)})
        if not layer_of:
            raise ValueError(f"nothing to cut: no solids on {layers} inside the cut box")
        drawing = g.HiddenLineDrawing.Compute(hidden, True)
        centre = g.Point3d(o)
        centre.Transform(drawing.WorldToHiddenLine)
        shift = (g.Transform.PlanarProjection(g.Plane.WorldXY)
                 * g.Transform.Translation(-centre.X, -centre.Y, 0))
        for seg in drawing.Segments:
            source = seg.ParentCurve
            seen = str(seg.SegmentVisibility)
            if seen not in ("Visible", "Hidden"):
                continue
            if str(source.SilhouetteType) == "SectionCut" and source.ClippingPlaneIndex == 0:
                continue                                        # drawn from the intersection above
            curve = seg.CurveGeometry.DuplicateCurve()
            depth = abs(centre.Z - curve.PointAt(curve.Domain.Mid).Z)
            curve.Transform(shift)
            key = str(source.SourceObject.Tag)
            out.append({"kind": "edge", "curve": curve, "source": key, "layer": layer_of[key][0],
                        "depth": depth, "hidden": seen == "Hidden", "object": layer_of[key][1]})
        return out

    def hatches(self, curves, style):
        tol = self.doc.ModelAbsoluteTolerance
        closed = [c for c in curves if c.IsClosed]
        if not closed:
            return []
        return list(self.rh.Geometry.Hatch.Create(
            closed, style["hatch"], math.radians(style["rotation"]), style["scale"], tol) or [])

    def tag(self, shape, oid):
        shape.SetUserString(SOURCE, oid)

    def join(self, curves):
        return list(self.rh.Geometry.Curve.JoinCurves(curves, self.doc.ModelAbsoluteTolerance * 10))

    def set_dashed(self, path, dash_mm):
        table, name = self.doc.Linetypes, "3B Hidden " + "-".join(f"{v:g}" for v in dash_mm)
        index = table.Find(name)
        if index < 0:
            linetype = self.rh.DocObjects.Linetype()
            linetype.Name = name
            for i, length in enumerate(dash_mm):
                linetype.AppendSegment(length, i % 2 == 0)
            index = table.Add(linetype)
        self._layer(path).LinetypeIndex = index

    def replace(self, path, items):
        self._model_view()
        layer = self._layer(path)
        for old in list(self.doc.Objects.FindByLayer(layer) or []):
            if old.Attributes.GetUserString(GEN):               # only what a previous run drew
                self.doc.Objects.Delete(old, True)
        att = self.rh.DocObjects.ObjectAttributes()
        att.LayerIndex = layer.Index
        att.SetUserString(GEN, path)
        for item in items:
            self.doc.Objects.Add(item, att)

    def add_detail(self, page, view, box, scale, mm):
        """A locked top detail at 1:scale showing only 2D::<view>; box in paper mm."""
        rh, g = self.rh, self.rh.Geometry
        x0, y0, x1, y1 = [v * mm for v in box]
        detail = page.AddDetailView(view, g.Point2d(x0, y0), g.Point2d(x1, y1),
                                    rh.Display.DefinedViewportProjection.Top)
        detail.Viewport.SetCameraTarget(g.Point3d.Origin, True)  # the 2D drawing is centred there
        detail.CommitViewportChanges()
        detail.DetailGeometry.SetScale(scale, rh.UnitSystem.Millimeters, 1, rh.UnitSystem.Millimeters)
        detail.DetailGeometry.IsProjectionLocked = True
        detail.Attributes.PlotWeightSource = rh.DocObjects.ObjectPlotWeightSource.PlotWeightFromObject
        detail.Attributes.PlotWeight = -1                        # the detail border does not print
        detail.CommitChanges()
        mine = f"{docstd.VIEWS}::{view}"
        for layer in list(self.doc.Layers):
            if not layer.IsDeleted:
                path = layer.FullPath
                show = path == mine or path.startswith(mine + "::") or mine.startswith(path + "::")
                layer.SetPerViewportVisible(detail.Viewport.Id, show)
                layer.SetPerViewportPersistentVisibility(detail.Viewport.Id, show)

    def layout(self, sheet):
        rh, g, view = self.rh, self.rh.Geometry, sheet["view"]
        mm = rh.RhinoMath.UnitScale(rh.UnitSystem.Millimeters, self.doc.PageUnitSystem)
        name = f"3BODY {view}"
        self.doc.ModelSpaceHatchScalingEnabled = False          # else details rescale every hatch again
        for old in list(self.doc.Views.GetPageViews()):
            if old.PageName == name:
                old.Close()
        page = self.doc.Views.AddPageView(name, sheet["page"][0] * mm, sheet["page"][1] * mm)
        x0, y0 = [v * mm for v in sheet["detail"][:2]]
        self.add_detail(page, view, sheet["detail"], sheet["scale"], mm)
        att = rh.DocObjects.ObjectAttributes()
        att.LayerIndex = self._layer(docstd.ROOT + "::ANNO").Index
        att.Space, att.ViewportId = rh.DocObjects.ActiveSpace.PageSpace, page.MainViewport.Id
        if "items" in sheet:                                     # notate.py draws the title and notation
            __import__("notate").draw(self, page, sheet, mm)
        else:
            text = g.TextEntity()
            text.Plane = g.Plane(g.Point3d(x0, y0 - 8 * mm, 0), g.Vector3d.ZAxis)
            text.PlainText, text.TextHeight, text.DimensionScale = sheet["label"], 3.5 * mm, 1.0
            self.doc.Objects.AddText(text, att)
        if sheet["frame"]:
            a, b, c, d = [v * mm for v in sheet["frame"]]
            att.PlotWeightSource = rh.DocObjects.ObjectPlotWeightSource.PlotWeightFromObject
            att.PlotWeight = sheet["frame_line"]
            self.doc.Objects.AddCurve(g.Rectangle3d(g.Plane.WorldXY, g.Point3d(a, b, 0),
                                                    g.Point3d(c, d, 0)).ToNurbsCurve(), att)
        before = self.doc.Views.ActiveView
        self.doc.Views.ActiveView = page
        page.SetPageAsActive()
        self.doc.Views.Redraw()
        dashed = (sheet["dashed"], *sheet.get("dashed_panels", []))
        solid = {x: x.LinetypeIndex for x in self.doc.Layers if not x.IsDeleted and x.FullPath in dashed}
        for layer in solid:
            layer.LinetypeIndex = -1        # Rhino would write loose dash pieces; pdf_dash.py dashes whole paths
        capture = rh.Display.ViewCaptureSettings(page, 600)
        capture.RasterMode = False
        capture.OutputColor = rh.Display.ViewCaptureSettings.ColorMode.BlackAndWhite
        pdf = rh.FileIO.FilePdf.Create()
        pdf.AddPage(capture)
        pdf.Write(sheet["out"])
        for layer, index in solid.items():
            layer.LinetypeIndex = index
        self.doc.Views.ActiveView = before
        self._model_view()


def _port(doc):
    return doc if hasattr(doc, "put_clipping_plane") else RhinoDraw(doc)


def _spec(port):
    spec = docstd.load_spec(port)
    if spec is None:
        raise ValueError("the document has no spec; run docstd.doc_setup first")
    return spec


def _cut(spec, view):
    if view not in spec.get("cuts", {}):
        raise ValueError(f"no cut named {view!r}; run cut_setup first")
    return spec["cuts"][view]


def cut_setup(doc, name, plane):
    """Add (or move) the named clipping plane on 3BODY::CUT and record it in spec["cuts"]."""
    port = _port(doc)
    spec = _spec(port)
    if not name.strip() or "::" in name:
        raise ValueError('a cut name must be non-empty and without "::"')
    if not any(plane["normal"]) or min(*plane["size"], plane["depth"]) <= 0:
        raise ValueError("a cut needs a non-zero normal and a positive size and depth")
    port.put_clipping_plane(name, plane, docstd.ROOT + "::CUT")
    spec.setdefault("cuts", {})[name] = plane
    docstd.store_spec(port, spec)


def _pattern_file(assets, entry):
    if str(assets["root"]) == "builtin":
        return None
    root = Path(assets["root"]).resolve()
    listed = assets.get("pat", [])
    pat = entry.get("pat")
    if pat not in listed:
        raise ValueError(f'each style needs a "pat" listed in spec assets.pat {listed}; got {pat!r}')
    path = (root / pat).resolve()
    if not path.is_file() or path.is_relative_to(PLUGIN):
        raise ValueError(f"pat file {path} is not a user file (missing, or bundled with the plugin)")
    return str(path)


def section_styles(doc, mapping):
    """mapping: {material layer: {"pattern", "pat", "scale", "rotation" (deg), "boundary" (width factor)}}."""
    port = _port(doc)
    spec = _spec(port)
    sys.path.append(str(PLUGIN / "skills" / "3body-drafter" / "scripts"))
    from assets_intake import resolve_root                      # the one place that asks for assets.root
    resolve_root(spec)
    files = {layer: _pattern_file(spec["assets"], e) for layer, e in mapping.items()}   # all valid first
    for layer, e in mapping.items():
        port.set_section_style(layer, {"hatch": port.hatch_index(e["pattern"], files[layer]),
                                       "scale": e.get("scale", 1.0), "rotation": e.get("rotation", 0.0),
                                       "boundary": e.get("boundary", 2.0)})
    spec.setdefault("section_styles", {}).update(mapping)
    docstd.store_spec(port, spec)


def _material_styles(port, spec, solids, rules, scale):
    """{solid key: hatch style} for the solids spec["materials"] names; every .pat is checked before use."""
    wanted = spec.get("materials", {})
    picked = {}
    for key, items in solids.items():
        layer = key[0]
        names = [*items[0].get("names", []), layer, layer.split("::")[-1]]
        entry = next((wanted[n] for n in names if n and n in wanted), None)
        if entry is not None:
            picked[key] = entry
    if not picked:
        return {}
    sys.path.append(str(PLUGIN / "skills" / "3body-drafter" / "scripts"))
    from assets_intake import resolve_root
    root, styles = resolve_root(spec), {}
    for key, entry in picked.items():
        rule = entry if isinstance(entry, dict) else rules.get(entry)
        if rule is None:
            raise ValueError(f"unknown material class {entry!r}; known: {sorted(rules)}")
        path = (Path(root) / rule["pat"]).resolve()
        if not path.is_file():
            raise ValueError(f"hatch pattern file {rule['pat']!r} for material {entry!r} is missing under {root}")
        styles[key] = (rule, str(path))
    unit = port.unit_mm()       # paper_unit_mm: paper length of one pattern unit, the same at any scale
    return {key: {"hatch": port.hatch_index(rule["pattern"], path), "rotation": rule.get("rotation", 0.0),
                  "scale": rule["paper_unit_mm"] * scale / unit} for key, (rule, path) in styles.items()}


def cut_to_2d(doc, view, layers=(docstd.ROOT + "::MODEL",), scale=50):
    """Draw the cut named `view` onto 2D::<view>::<line class> with the pens of 1:`scale`.
    Returns the count per class and the layers of cut solids left without a hatch."""
    port = _port(doc)
    spec = _spec(port)
    cut = _cut(spec, view)
    standard = json.loads(docstd.STANDARD.read_text(encoding="utf-8"))
    pens = standard["section_lines"]["pens_mm_by_scale"].get(str(scale))
    if pens is None:
        raise ValueError(f"no pens for 1:{scale} in {docstd.STANDARD.name} section_lines")
    found, solids, occluded = {k: [] for k in CLASSES}, {}, {}
    beyond = cut.get("beyond")
    origin = {}
    for item in port.section(list(layers), cut):
        key = (item["layer"], item["source"])
        if "object" in item:
            origin[key] = item["object"]
            port.tag(item["curve"], item["object"])
        if item["kind"] == "cut":
            found["cut"].append(item["curve"])
            solids.setdefault(key, []).append(item)
        elif item.get("hidden"):
            occluded.setdefault(key, []).append(item["curve"])
        else:
            far = beyond is not None and item["depth"] > beyond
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
    for kind in CLASSES:
        port.ensure_layer(f"{base}::{kind}", pens[kind])
        port.replace(f"{base}::{kind}", found[kind])
    port.set_dashed(base + "::hidden", standard["section_lines"]["hidden_dash_mm"])
    if view not in port.named_views():
        port.add_named_view(view)
    spec["views"] = list(dict.fromkeys([*spec.get("views", []), view]))
    spec.setdefault("line_scales", {})[view] = scale
    docstd.store_spec(port, spec)
    return {**{k: len(v) for k, v in found.items()}, "unstyled": sorted(unstyled)}


def layout_pdf(doc, view, frame, out, scale=None, unit_mm=None, compose=None):
    """Layout with one detail of 2D::<view> at an ISO 5455 scale, written as a vector PDF."""
    if frame not in ("iso5457", "office", "none"):
        raise ValueError(ASK_FRAME)
    port = _port(doc)
    spec = _spec(port)
    cut = _cut(spec, view)
    scale = scale or spec.get("line_scales", {}).get(view)      # the scale the pens were chosen for
    sheet_rules = json.loads(docstd.STANDARD.read_text(encoding="utf-8"))["sheet"]
    width, height = PAPERS[spec.get("paper", docstd.DEFAULT_PAPER)]
    m = sheet_rules["margins_mm"][sheet_rules["frame_margins"][frame]]
    box = (m["left"], m["bottom"], width - m["right"], height - m["top"])
    size = [v * (unit_mm or port.unit_mm()) for v in cut["size"]]
    fits = [n for n in ([scale] if scale else SCALES)
            if size[0] / n <= box[2] - box[0] and size[1] / n <= box[3] - box[1] - 16]
    if not fits:
        raise ValueError(f"the {cut['size']} cut does not fit {width}x{height} mm at 1:{scale or SCALES[-1]}")
    n = fits[0]
    left, bottom = (box[0] + box[2] - size[0] / n) / 2, (box[1] + box[3] - size[1] / n) / 2
    sheet = {"view": view, "page": (width, height), "scale": n, "frame": None if frame == "none" else box,
             "detail": (left, bottom, left + size[0] / n, bottom + size[1] / n),
             "dashed": f"{docstd.VIEWS}::{view}::hidden",
             "frame_line": sheet_rules["frame_line_mm"], "label": f"{view.upper()}   1:{n}", "out": str(out)}
    if compose:
        compose(sheet)                          # notate.py: moves the detail and adds sheet["items"]
    port.layout(sheet)
    spec["sheet"] = {**spec.get("sheet", {}), "frame": frame}
    docstd.store_spec(port, spec)
    return sheet
