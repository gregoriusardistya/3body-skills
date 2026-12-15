"""drawkit port: the only drawkit code that touches RhinoCommon, plus the helpers that pick the port and the spec."""
import math
from pathlib import Path

import docstd
import drawkit_explode
import drawkit_persp

GEN = "3body.gen"
SILHOUETTE = ("Projecting", "TangentProjects", "Crease", "Boundary")
OUTLINE = ("Projecting", "TangentProjects")      # perspective: only true outlines take the heavy pen
SOURCE = "3body.source"             # on each drawn geometry: the id of the model object it comes from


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

    def _guard_clones(self, solids):
        """Refuse layers that hold the same geometry (design alternatives): every shared piece would be drawn twice."""
        sig = {}
        for shape, _, path, names in solids:
            box = shape.GetBoundingBox(True)
            key = (type(shape).__name__, tuple(round(v) for v in (*box.Min, *box.Max)), names[1])
            sig.setdefault(path, set()).add(key)
        pairs = drawkit_explode.clones(sig)
        if pairs:
            raise ValueError("these layers hold the same geometry, probably design alternatives; draw one: "
                             + "; ".join(f"{a} = {b}" for a, b in pairs))

    def explode(self, groups, axis, gap=None):
        """Temporary copies of each group's solids on 3BODY::TEMP::<i>, moved along `axis`. The model never moves.
        A group takes the objects of its layers (and "names"); each Rhino id lands in one group only. Offset "auto"
        stacks the groups by their Rhino bounding boxes, `gap` apart. self.links gets four corner links per moved part."""
        g, rh = self.rh.Geometry, self.rh
        every = rh.DocObjects.ObjectEnumeratorSettings()
        every.HiddenObjects = every.LockedObjects = every.NormalObjects = True
        layers = list(dict.fromkeys(p for grp in groups for p in grp["layers"]))
        solids = list(self._solids(self.doc.Objects.GetObjectList(every), layers, g.Transform.Identity))
        self._guard_clones(solids)
        placed = drawkit_explode.assign([(str(oid), path, names[1]) for _, oid, path, names in solids], groups)
        members = [[] for _ in groups]
        for shape, oid, path, names in solids:
            if str(oid) in placed:
                members[placed.pop(str(oid))].append((shape, oid))
        boxes = []
        for part in members:
            box = g.BoundingBox.Empty
            for shape, _ in part:
                box.Union(shape.GetBoundingBox(True))
            boxes.append(([*box.Min], [*box.Max]) if box.IsValid else ([0, 0, 0], [0, 0, 0]))
        move = (drawkit_explode.offsets(boxes, axis, gap) if groups[0].get("offset") == "auto"
                else [grp["offset"] for grp in groups])
        unit, index = {"x": g.Vector3d.XAxis, "y": g.Vector3d.YAxis, "z": g.Vector3d.ZAxis}[axis], "xyz".index(axis)
        self.temp_ids, self.origin_of, self.links, paths = [], {}, [], []
        for i, part in enumerate(members):
            path = f"{docstd.ROOT}::TEMP::{i}"
            self.ensure_layer(path, 0.0)
            paths.append(path)
            att = rh.DocObjects.ObjectAttributes()
            att.LayerIndex = self._layer(path).Index
            biggest = (-1.0, None)
            for shape, oid in part:
                biggest = max(biggest, (shape.GetBoundingBox(True).Diagonal.Length, str(oid)))
                shape.Transform(g.Transform.Translation(unit * move[i]))
                new = self.doc.Objects.Add(shape, att)
                self.temp_ids.append(new)
                self.origin_of[str(new)] = str(oid)
            if move[i] and part:                              # links: the box corners on the side the part leaves
                lo, hi = boxes[i]
                edge = lo[index] if move[i] > 0 else hi[index]
                corners = [g.Point3d(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
                self.links += [(biggest[1], c, c + unit * move[i]) for c in corners if abs(c[index] - edge) < 1e-6]
        self.offsets = move
        return paths

    def discard_temp(self):
        """Delete the temporary copies and their layers; the model stays as it was."""
        for oid in getattr(self, "temp_ids", []):
            self.doc.Objects.Delete(oid, True)
        for layer in [x for x in self.doc.Layers if not x.IsDeleted and x.FullPath.startswith(docstd.ROOT + "::TEMP")]:
            self.doc.Layers.Delete(layer.Index, True)
        self.temp_ids, self.links = [], []

    def section(self, layers, cut):
        g, tol = self.rh.Geometry, self.doc.ModelAbsoluteTolerance
        o, x, y, n = self._frame(cut)
        w, h, depth = *cut["size"], cut["depth"]
        axo = cut.get("type") in ("axonometric", "exploded")      # the camera looks at the target from both sides
        persp = cut.get("type") == "perspective"
        clip = cut.get("clip")
        box = g.BoundingBox([o + x * (i * w / 2) + y * (j * h / 2) - n * k
                             for i in (-1, 1) for j in (-1, 1) for k in (-depth if axo else 0, depth)])
        view = self.rh.DocObjects.ViewportInfo()
        if persp:
            far = depth
            self._perspective(view, cut)
        else:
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
        if persp:
            cut_plane = None                                    # central projection: no cut, no clipping
        elif axo:                                               # optional cutaway: the clip normal points to the removed side
            cut_plane = g.Plane(g.Point3d(*clip["origin"]), g.Vector3d(*clip["normal"])) if clip else None
            if clip:
                hidden.AddClippingPlane(cut_plane)
        else:
            cut_plane = g.Plane(o, n)
            hidden.AddClippingPlane(cut_plane)                  # removes the viewer's side
            hidden.AddClippingPlane(g.Plane(o - n * depth, -n))     # and everything past the depth
        flat = g.Transform.PlaneToPlane(g.Plane(o, x, y), g.Plane.WorldXY)
        out, layer_of = [], {}
        every = self.rh.DocObjects.ObjectEnumeratorSettings()   # the named layers may be switched off
        every.HiddenObjects = every.LockedObjects = every.NormalObjects = True
        solids = list(self._solids(self.doc.Objects.GetObjectList(every), layers, g.Transform.Identity))
        self._guard_clones(solids)
        meshes = set()                                          # keys of mesh sources: no heavy pen on triangle edges
        for shape, oid, path, names in solids:
            b = shape.GetBoundingBox(True)
            if (not persp and not g.BoundingBox.Intersection(box, b).IsValid) or not hidden.AddGeometry(shape, str(len(layer_of))):
                continue
            key = str(len(layer_of))
            layer_of[key] = (path, getattr(self, "origin_of", {}).get(str(oid), str(oid)))   # exploded: the original id
            if isinstance(shape, g.Mesh):
                meshes.add(key)
            if cut_plane is None:
                continue
            if isinstance(shape, g.Mesh):
                lines = [p.ToNurbsCurve() for p in g.Intersect.Intersection.MeshPlane(shape, cut_plane) or []]
            else:
                brep = shape if isinstance(shape, g.Brep) else shape.ToBrep()
                lines = list(g.Intersect.Intersection.BrepPlane(brep, cut_plane, tol)[1] or [])
            for curve in g.Curve.JoinCurves(lines, tol * 10) if lines else []:
                if not axo:
                    curve.Transform(flat)                       # an axonometric clip outline is projected below
                out.append({"kind": "cut", "curve": curve, "source": key, "layer": path, "names": names,
                            "object": layer_of[key][1], "raw": axo})
        if not layer_of:
            raise ValueError(f"nothing to cut: no solids on {layers} inside the cut box")
        drawing = g.HiddenLineDrawing.Compute(hidden, True)
        centre = g.Point3d(o)
        centre.Transform(drawing.WorldToHiddenLine)
        shift = (g.Transform.PlanarProjection(g.Plane.WorldXY)
                 * g.Transform.Translation(-centre.X, -centre.Y, 0))
        if persp:                                               # true size at the target distance, as the cut window says
            side = g.Point3d(o + x)
            side.Transform(drawing.WorldToHiddenLine)
            shift = g.Transform.Scale(g.Point3d.Origin, 1 / abs(side.X - centre.X)) * shift
            along = lambda t: self._flat_depth(drawing, cut, t)
        for item in out:
            if item.pop("raw", False):
                item["curve"].Transform(drawing.WorldToHiddenLine)
                item["curve"].Transform(shift)
        for oid, p0, p1 in getattr(self, "links", []):
            a, b = g.Point3d(p0), g.Point3d(p1)
            a.Transform(drawing.WorldToHiddenLine)
            b.Transform(drawing.WorldToHiddenLine)
            link = g.LineCurve(a, b)
            link.Transform(shift)
            out.append({"kind": "link", "curve": link, "source": "link:" + oid, "layer": layers[0], "object": oid})
        for seg in drawing.Segments:
            source = seg.ParentCurve
            seen = str(seg.SegmentVisibility)
            if seen not in ("Visible", "Hidden"):
                continue
            if str(source.SilhouetteType) == "SectionCut" and source.ClippingPlaneIndex == 0:
                continue                                        # drawn from the intersection above
            curve = seg.CurveGeometry.DuplicateCurve()
            depth = abs(centre.Z - curve.PointAt(curve.Domain.Mid).Z)
            if persp:                                           # Rhino's depth is not metric: find the camera distance
                depth = self._camera_distance(along, curve.PointAt(curve.Domain.Mid).Z, far)
            curve.Transform(shift)
            key = str(source.SourceObject.Tag)
            out.append({"kind": "edge", "curve": curve, "source": key, "layer": layer_of[key][0],
                        "depth": depth, "hidden": seen == "Hidden", "object": layer_of[key][1],
                        "silhouette": str(source.SilhouetteType) in drawkit_persp.silhouette_types(SILHOUETTE, OUTLINE, persp, key in meshes)})   # Rhino: one face turns to the view, the other away
        return out

    def _perspective(self, view, cut):
        """Camera of a perspective cut (location, target, lens): 36 x 24 mm frame, near plane 0.1 m."""
        g, cam = self.rh.Geometry, cut["camera"]
        loc, tgt = g.Point3d(*cam["location"]), g.Point3d(*cam["target"])
        view.ChangeToPerspectiveProjection(loc.DistanceTo(tgt), True, cam["lens_mm"])   # first: on a parallel view it moves the eye back
        view.SetCameraLocation(loc)
        view.SetCameraDirection(tgt - loc)
        view.SetCameraUp(g.Vector3d.ZAxis)
        near = 100 / self.unit_mm()                             # 0.1 m
        view.SetFrustum(-near * 18 / cam["lens_mm"], near * 18 / cam["lens_mm"], -near * 12 / cam["lens_mm"],
                        near * 12 / cam["lens_mm"], near, cut["depth"])

    def _flat_depth(self, drawing, cut, t):
        """Rhino's depth value of the point t units from the camera along the view axis."""
        g, cam = self.rh.Geometry, cut["camera"]
        loc, tgt = g.Point3d(*cam["location"]), g.Point3d(*cam["target"])
        direction = tgt - loc
        direction.Unitize()
        p = loc + direction * t
        p.Transform(drawing.WorldToHiddenLine)
        return p.Z

    @staticmethod
    def _camera_distance(depth_of, z, far):
        """Bisection: the distance t whose Rhino depth value is z (the value grows with t)."""
        lo, hi = 0.0, far
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if depth_of(mid) < z else (lo, mid)
        return (lo + hi) / 2

    def named_view_camera(self, name):
        """location, target, lens of a named Rhino view (a copy: the view is only read)."""
        for named in self.doc.NamedViews:
            if named.Name == name:
                vp = named.Viewport
                return {"location": [*vp.CameraLocation], "target": [*vp.TargetPoint], "lens_mm": vp.Camera35mmLensLength}
        raise ValueError(f"no named view {name!r}")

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

    def translate_items(self, items, offset):
        xf = self.rh.Geometry.Transform.Translation(offset[0], offset[1], 0.0)
        for item in items:
            item.Transform(xf)

    def add_picture_frame(self, path, layer, origin, width, height):
        self._model_view()
        g = self.rh.Geometry
        plane = g.Plane(g.Point3d(origin[0] - width / 2, origin[1] - height / 2, -0.01),
                        g.Vector3d.XAxis, g.Vector3d.YAxis)
        oid = self.doc.Objects.AddPictureFrame(plane, str(path), False, width, height, True, False)
        obj = self.doc.Objects.FindId(oid)
        if obj is not None:
            att = obj.Attributes.Duplicate()
            att.LayerIndex = self._layer(layer).Index
            att.SetUserString(GEN, layer)
            self.doc.Objects.ModifyAttributes(obj, att, True)
        return oid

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

    def add_detail(self, page, view, box, scale, mm, target=(0.0, 0.0)):
        """A locked top detail at 1:scale showing only 2D::<view>; box in paper mm."""
        rh, g = self.rh, self.rh.Geometry
        x0, y0, x1, y1 = [v * mm for v in box]
        detail = page.AddDetailView(view, g.Point2d(x0, y0), g.Point2d(x1, y1),
                                    rh.Display.DefinedViewportProjection.Top)
        detail.Viewport.SetCameraTarget(g.Point3d(target[0], target[1], 0), True)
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
        self.add_detail(page, view, sheet["detail"], sheet["scale"], mm, target=sheet.get("slot_origin", (0.0, 0.0)))
        self.ensure_layer(docstd.ROOT + "::SHEET", sheet["frame_line"])
        self.ensure_layer(docstd.ROOT + "::ANNO::TEXT", 0.18)
        att = rh.DocObjects.ObjectAttributes()
        att.LayerIndex = self._layer(docstd.ROOT + "::ANNO::TEXT").Index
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
            att.LayerIndex = self._layer(docstd.ROOT + "::SHEET").Index
            att.PlotWeightSource = rh.DocObjects.ObjectPlotWeightSource.PlotWeightFromObject
            att.PlotWeight = sheet["frame_line"]
            self.doc.Objects.AddCurve(g.Rectangle3d(g.Plane.WorldXY, g.Point3d(a, b, 0),
                                                    g.Point3d(c, d, 0)).ToNurbsCurve(), att)
        before = self.doc.Views.ActiveView
        self.doc.Views.ActiveView = page
        page.SetPageAsActive()
        self.doc.Views.Redraw()
        if sheet.get("out"):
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
            if not sheet.get("keep_active"):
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
