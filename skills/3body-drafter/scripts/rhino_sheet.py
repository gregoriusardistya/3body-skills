"""rhino_sheet.py - materialize categorized DXF sheets inside Rhino 8 Model Space + Layout Tabs (zero black box, zero stray files).
Usage:
  rhino_sheet.py plan s1.dxf [s2.dxf ...]
  rhino_sheet.py snippet s1.dxf [s2.dxf ...] [--pdf out.pdf]"""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="rhino_sheet.py {plan|snippet} s1.dxf [s2.dxf ...] [--pdf out.pdf]",
                            description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])

import argparse, json, math, os
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dxf_categorize as CAT
import dxfkit
import stylekit as SK


def _parse_rgb(raw):
    if not raw:
        return None
    try:
        vals = [max(0, min(255, int(v.strip()))) for v in str(raw).split(",")]
        return tuple(vals[:3]) if len(vals) >= 3 else None
    except ValueError:
        return None


def _entity_rgb(e, lay_colors, default_ink, accent_rgb):
    from ezdxf import colors as ezcolors
    tc = e.dxf.get("true_color", 0)
    if tc:
        return list(ezcolors.int2rgb(tc))
    c = e.dxf.get("color", 256)
    if c == 256:
        c = lay_colors.get(e.dxf.layer, 7)
    if e.dxf.layer.startswith("X-ACC") and accent_rgb and c in (7, 256):
        return list(accent_rgb)
    if 1 <= c <= 255 and c != 7:
        return list(ezcolors.aci2rgb(c))
    return list(default_ink)


def extract_sheet(dxf_path, sheet_name=None):
    """Extract categorized 2D geometry, text, hatches, rasters, and paper metadata from a DXF file."""
    import ezdxf
    from ezdxf import path as ezpath
    doc = ezdxf.readfile(str(dxf_path))
    msp = doc.modelspace()
    scale = float(doc.header.get("$LTSCALE", 1.0)) or 1.0
    xs, ys = [], []
    for e in msp.query("LWPOLYLINE"):
        if e.dxf.layer == "A-SHEET-THIN":
            for p in e.get_points():
                xs.append(p[0]); ys.append(p[1])
    paper_var = doc.header.custom_vars.get("3B_PAPER")
    if xs:
        pw, ph = float(max(xs) - min(xs)) / scale, float(max(ys) - min(ys)) / scale
    elif paper_var:
        pw, ph = map(float, paper_var.split("x"))
    else:
        pw, ph = map(float, dxfkit.SIZES["A2"])
    orient = doc.header.custom_vars.get("3B_ORIENTATION") or ("portrait" if ph > pw else "landscape")
    frame = doc.header.custom_vars.get("3B_FRAME") or "iso5457"
    mode = (doc.header.custom_vars.get("3B_MODE") or "working").strip().lower()
    bg_rgb = _parse_rgb(doc.header.custom_vars.get("3B_BG_RGB"))
    ink_rgb = _parse_rgb(doc.header.custom_vars.get("3B_INK_RGB")) or (0, 0, 0)
    accent_rgb = _parse_rgb(doc.header.custom_vars.get("3B_ACCENT_RGB"))
    rasters = []
    if doc.header.custom_vars.get("3B_RASTERS"):
        try:
            rasters = json.loads(doc.header.custom_vars.get("3B_RASTERS"))
        except ValueError:
            rasters = []

    lay_lw = {l.dxf.name: (l.dxf.lineweight / 100.0 if l.dxf.lineweight > 0 else 0.25) for l in doc.layers}
    lay_lt = {l.dxf.name: l.dxf.linetype for l in doc.layers}
    lay_col = {l.dxf.name: l.color for l in doc.layers}
    buckets = {c: [] for c in CAT.CATEGORIES}

    def add_entity(e, force_cat=None, force_layer=None):
        t = e.dxftype()
        if t in ("INSERT", "DIMENSION"):
            parent_cat, parent_lay = CAT.classify_entity(e)
            for v in e.virtual_entities():
                if v.dxftype() == "POINT":
                    continue
                if v.dxftype() in ("TEXT", "MTEXT"):
                    add_entity(v, "TEXT", "A-ANNO-TEXT")
                else:
                    add_entity(v, parent_cat, parent_lay)
            return
        if t == "POINT":
            return
        cat, can_lay = (force_cat, force_layer) if force_cat else CAT.classify_entity(e)
        lw_raw = e.dxf.get("lineweight", -1)
        lw_mm = lw_raw / 100.0 if lw_raw and lw_raw > 0 else lay_lw.get(e.dxf.layer, 0.25)
        lt = e.dxf.get("linetype", "BYLAYER")
        if lt in ("BYLAYER", "BYBLOCK"):
            lt = lay_lt.get(e.dxf.layer, "Continuous")
        rgb = _entity_rgb(e, lay_col, ink_rgb, accent_rgb)
        if t == "CIRCLE":
            buckets[cat].append({"kind": "circle", "layer": can_lay, "center": [e.dxf.center.x, e.dxf.center.y],
                                 "radius": float(e.dxf.radius), "lw_mm": lw_mm, "linetype": lt, "rgb": rgb})
        elif t in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "ELLIPSE", "SPLINE"):
            p = ezpath.make_path(e)
            for sp in p.sub_paths():
                pts = [[float(v.x), float(v.y)] for v in sp.flattening(0.05 * scale)]
                if len(pts) > 1:
                    buckets[cat].append({"kind": "polyline", "layer": can_lay, "pts": pts,
                                         "closed": bool(sp.is_closed), "lw_mm": lw_mm, "linetype": lt, "rgb": rgb})
        elif t == "HATCH":
            subs = [[[float(v.x), float(v.y)] for v in sp.flattening(0.05 * scale)] for sp in ezpath.make_path(e).sub_paths()]
            subs = [s for s in subs if len(s) > 2]
            if subs:
                buckets[cat].append({"kind": "hatch", "layer": can_lay, "paths": subs, "solid": bool(e.dxf.solid_fill), "rgb": rgb})
        elif t == "SOLID":
            v = [[e.dxf.vtx0.x, e.dxf.vtx0.y], [e.dxf.vtx1.x, e.dxf.vtx1.y], [e.dxf.vtx3.x, e.dxf.vtx3.y], [e.dxf.vtx2.x, e.dxf.vtx2.y]]
            buckets[cat].append({"kind": "hatch", "layer": can_lay, "paths": [v], "solid": True, "rgb": rgb})
        elif t == "TEXT":
            ha, va = e.dxf.get("halign", 0), e.dxf.get("valign", 0)
            p = e.dxf.align_point if (ha or va) else e.dxf.insert
            buckets["TEXT"].append({"kind": "text", "layer": "A-ANNO-TEXT", "pos": [float(p.x), float(p.y)],
                                    "cap": float(e.dxf.height), "text": e.dxf.text, "rot": float(e.dxf.get("rotation", 0.0)),
                                    "halign": ha, "valign": va, "bold": "BOLD" in (e.dxf.get("style", "") or "").upper(), "rgb": rgb})
        elif t == "MTEXT":
            ap = e.dxf.get("attachment_point", 1)
            ha = {1: 0, 2: 1, 3: 2}[(ap - 1) % 3 + 1]; va = {0: 3, 1: 2, 2: 1}[(ap - 1) // 3]
            buckets["TEXT"].append({"kind": "text", "layer": "A-ANNO-TEXT", "pos": [float(e.dxf.insert.x), float(e.dxf.insert.y)],
                                    "cap": float(e.dxf.char_height), "text": e.plain_text().replace("\n", " "),
                                    "rot": float(e.dxf.get("rotation", 0.0)), "halign": ha, "valign": va, "bold": False, "rgb": rgb})

    for ent in msp:
        add_entity(ent)

    return {
        "name": sheet_name or Path(dxf_path).stem,
        "dxf": str(dxf_path),
        "paper_mm": [pw, ph],
        "orientation": orient,
        "scale": scale,
        "frame": frame,
        "mode": mode,
        "bg_rgb": list(bg_rgb) if bg_rgb else None,
        "rasters": rasters,
        "categories": buckets,
    }


def plan_sheets(dxf_paths, spacing_factor=None):
    """Compute non-overlapping Model Space slots for one or more DXF sheets."""
    sheets = []
    cursor_x = 0.0
    comp = SK.STD.get("sheet_composition") or {}
    for p in dxf_paths:
        sh = extract_sheet(p)
        pw, ph = sh["paper_mm"]
        sc = sh["scale"]
        w_m, h_m = pw * sc, ph * sc
        sh["slot_origin"] = [round(cursor_x, 3), 0.0]
        sh["slot_size_model"] = [round(w_m, 3), round(h_m, 3)]
        sheets.append(sh)
        sf = spacing_factor if spacing_factor is not None else float((comp.get(sh["mode"]) or {}).get("spacing_factor", 1.15))
        cursor_x += w_m * sf
    return {
        "ok": True,
        "sheets": [
            {
                "name": s["name"], "dxf": s["dxf"], "paper_mm": s["paper_mm"],
                "orientation": s["orientation"], "scale": s["scale"], "frame": s["frame"], "mode": s["mode"],
                "slot_origin": s["slot_origin"], "slot_size_model": s["slot_size_model"],
                "counts": {k: len(v) for k, v in s["categories"].items()},
                "rasters": s["rasters"],
            }
            for s in sheets
        ],
        "_extracted": sheets,
    }


class RhinoSheetPort:
    """RhinoCommon adapter that materializes 6-category sheets in Model Space + Layout Tabs."""
    GEN_KEY = "3body.gen"

    def __init__(self, doc):
        import Rhino
        self.doc, self.rh = doc, Rhino

    def _layer(self, path):
        idx = self.doc.Layers.FindByFullPath(path, -1)
        return self.doc.Layers[idx] if idx >= 0 else None

    def _linetype_index(self, name):
        u = (name or "").upper()
        if "CENTER" in u or "DASH" in u or "HIDDEN" in u or "DOT" in u:
            tag = "3B Dashed" if ("DASH" in u or "HIDDEN" in u) else ("3B Center" if "CENTER" in u else "3B Dot")
            idx = self.doc.Linetypes.Find(tag)
            if idx < 0:
                lt = self.rh.DocObjects.Linetype(); lt.Name = tag
                segs = [10.0, 1.5, 2.0, 1.5] if "CENTER" in u else ([3.0, 1.2] if ("DASH" in u or "HIDDEN" in u) else [0.5, 1.5])
                for i, v in enumerate(segs):
                    lt.AppendSegment(v, i % 2 == 0)
                idx = self.doc.Linetypes.Add(lt)
            return idx
        return -1

    def ensure_sheet_layer(self, path, plot_weight_mm=0.25, linetype="Continuous", rgb=None):
        import System
        parts = path.split("::")
        for i in range(len(parts)):
            sub = "::".join(parts[:i + 1])
            if self._layer(sub) is None:
                lay = self.rh.DocObjects.Layer(); lay.Name = parts[i]
                if i:
                    lay.ParentLayerId = self._layer("::".join(parts[:i])).Id
                self.doc.Layers.Add(lay)
        lay = self._layer(path)
        lay.PlotWeight = float(plot_weight_mm)
        lay.LinetypeIndex = self._linetype_index(linetype)
        if rgb:
            lay.Color = System.Drawing.Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))
        return lay.Index

    def _model_view(self):
        if isinstance(self.doc.Views.ActiveView, self.rh.Display.RhinoPageView):
            views = list(self.doc.Views.GetViewList(True, False))
            if views:
                self.doc.Views.ActiveView = views[0]

    def clear_generated(self, sheet_root):
        self._model_view()
        for lay in list(self.doc.Layers):
            if not lay.IsDeleted and (lay.FullPath == sheet_root or lay.FullPath.startswith(sheet_root + "::")):
                for obj in list(self.doc.Objects.FindByLayer(lay) or []):
                    if obj.Attributes.GetUserString(self.GEN_KEY) == sheet_root:
                        self.doc.Objects.Delete(obj, True)

    def add_geometry(self, layer_path, items, sheet_root, slot_origin):
        import System
        rh, g = self.rh, self.rh.Geometry
        self._model_view()
        lidx = self._layer(layer_path).Index
        mm = rh.RhinoMath.UnitScale(rh.UnitSystem.Millimeters, self.doc.ModelUnitSystem)
        sx, sy = slot_origin
        P = lambda x, y: g.Point3d((x + sx) * mm, (y + sy) * mm, 0.0)
        for it in items:
            att = rh.DocObjects.ObjectAttributes()
            att.LayerIndex = lidx
            att.SetUserString(self.GEN_KEY, sheet_root)
            if it.get("lw_mm"):
                att.PlotWeightSource = rh.DocObjects.ObjectPlotWeightSource.PlotWeightFromObject
                att.PlotWeight = float(it["lw_mm"])
            if it.get("rgb"):
                r, gr, b = it["rgb"]
                att.ColorSource = rh.DocObjects.ObjectColorSource.ColorFromObject
                att.ObjectColor = System.Drawing.Color.FromArgb(int(r), int(gr), int(b))
            k = it["kind"]
            if k == "polyline":
                pts = [P(x, y) for x, y in it["pts"]]
                if it.get("closed") and pts and pts[0].DistanceTo(pts[-1]) > 1e-6:
                    pts.append(pts[0])
                self.doc.Objects.AddCurve(g.PolylineCurve(pts), att)
            elif k == "circle":
                cx, cy = it["center"]
                self.doc.Objects.AddCircle(g.Circle(P(cx, cy), it["radius"] * mm), att)
            elif k == "hatch":
                solid = self.rh.DocObjects.HatchPattern.Defaults.Solid
                sidx = next((p.Index for p in self.doc.HatchPatterns if p.Name == solid.Name and not p.IsDeleted), -1)
                if sidx < 0:
                    sidx = self.doc.HatchPatterns.Add(solid)
                for path in it["paths"]:
                    pts = [P(x, y) for x, y in path]
                    if pts and pts[0].DistanceTo(pts[-1]) > 1e-6:
                        pts.append(pts[0])
                    crv = g.PolylineCurve(pts)
                    for hc in g.Hatch.Create(crv, sidx, 0.0, 1.0, self.doc.ModelAbsoluteTolerance) or []:
                        self.doc.Objects.AddHatch(hc, att)
            elif k == "text":
                px, py = it["pos"]
                plane = g.Plane(P(px, py), g.Vector3d.ZAxis)
                if abs(it.get("rot", 0.0)) > 1e-3:
                    plane.Rotate(math.radians(it["rot"]), g.Vector3d.ZAxis)
                te = g.TextEntity()
                te.Plane = plane
                te.PlainText = it["text"]
                te.TextHeight = float(it["cap"]) * mm
                te.DimensionScale = 1.0
                ha, va = it.get("halign", 0), it.get("valign", 0)
                vert_map = {3: g.TextJustification.Top, 2: g.TextJustification.Middle}
                horiz_map = {1: g.TextJustification.Center, 4: g.TextJustification.Center, 2: g.TextJustification.Right}
                te.Justification = (vert_map.get(va, g.TextJustification.Bottom) | horiz_map.get(ha, g.TextJustification.Left))
                self.doc.Objects.AddText(te, att)

    def add_picture_frame(self, layer_path, image_path, box_model, sheet_root):
        rh, g = self.rh, self.rh.Geometry
        self._model_view()
        mm = rh.RhinoMath.UnitScale(rh.UnitSystem.Millimeters, self.doc.ModelUnitSystem)
        x0, y0, x1, y1 = [v * mm for v in box_model]
        lidx = self._layer(layer_path).Index
        plane = g.Plane(g.Point3d(x0, y0, -0.5 * mm), g.Vector3d.XAxis, g.Vector3d.YAxis)
        oid = self.doc.Objects.AddPictureFrame(plane, str(image_path), False, x1 - x0, y1 - y0, True, False)
        obj = self.doc.Objects.FindId(oid)
        if obj is not None:
            att = obj.Attributes.Duplicate()
            att.LayerIndex = lidx
            att.SetUserString(self.GEN_KEY, sheet_root)
            self.doc.Objects.ModifyAttributes(obj, att, True)

    def create_layout_tab(self, tab_name, paper_mm, scale, slot_center_mm, visible_root, keep_active=True):
        rh, g = self.rh, self.rh.Geometry
        pmm = rh.RhinoMath.UnitScale(rh.UnitSystem.Millimeters, self.doc.PageUnitSystem)
        mmm = rh.RhinoMath.UnitScale(rh.UnitSystem.Millimeters, self.doc.ModelUnitSystem)
        for old in list(self.doc.Views.GetPageViews()):
            if old.PageName == tab_name:
                old.Close()
        pw, ph = paper_mm
        page = self.doc.Views.AddPageView(tab_name, pw * pmm, ph * pmm)
        detail = page.AddDetailView(tab_name, g.Point2d(0.0, 0.0), g.Point2d(pw * pmm, ph * pmm),
                                    rh.Display.DefinedViewportProjection.Top)
        detail.Viewport.SetCameraTarget(g.Point3d(slot_center_mm[0] * mmm, slot_center_mm[1] * mmm, 0.0), True)
        detail.CommitViewportChanges()
        detail.DetailGeometry.SetScale(scale, rh.UnitSystem.Millimeters, 1, rh.UnitSystem.Millimeters)
        detail.DetailGeometry.IsProjectionLocked = True
        detail.Attributes.PlotWeightSource = rh.DocObjects.ObjectPlotWeightSource.PlotWeightFromObject
        detail.Attributes.PlotWeight = -1
        detail.CommitChanges()
        for lay in list(self.doc.Layers):
            if not lay.IsDeleted:
                p = lay.FullPath
                show = p == visible_root or p.startswith(visible_root + "::") or visible_root.startswith(p + "::")
                lay.SetPerViewportVisible(detail.Viewport.Id, show)
                lay.SetPerViewportPersistentVisibility(detail.Viewport.Id, show)
        if keep_active:
            self.doc.Views.ActiveView = page
            page.SetPageAsActive()
            self.doc.Views.Redraw()
        else:
            self._model_view()
        return tab_name

    def export_layout_pdf(self, tab_names, out_pdf):
        rh = self.rh
        pdf = rh.FileIO.FilePdf.Create()
        pages = {p.PageName: p for p in self.doc.Views.GetPageViews()}
        for nm in tab_names:
            pg = pages[nm]
            self.doc.Views.ActiveView = pg
            pg.SetPageAsActive()
            cap = rh.Display.ViewCaptureSettings(pg, 600)
            cap.RasterMode = False
            pdf.AddPage(cap)
        pdf.Write(str(out_pdf))
        return str(out_pdf)


def materialize(doc, dxf_paths, export_pdf=None, keep_layout_active=True):
    """Materialize categorized DXF sheets into Rhino Model Space slots + Layout Tabs."""
    port = doc if hasattr(doc, "ensure_sheet_layer") else RhinoSheetPort(doc)
    plan = plan_sheets(dxf_paths)
    cats_cfg = SK.STD.get("element_categories", {})
    tabs, counts_all, slots = [], {}, {}
    for sh in plan["_extracted"]:
        name = sh["name"]
        root = f"3BODY::SHEETS::{name}"
        sx, sy = sh["slot_origin"]
        sc = sh["scale"]
        pw, ph = sh["paper_mm"]
        slots[name] = sh["slot_origin"]
        port.clear_generated(root)
        counts_all[name] = {}

        # Optional background solid if bg_rgb is set
        if sh.get("bg_rgb"):
            r_lay = f"{root}::{cats_cfg['RASTER']['rhino_layer']}::A-BG-GROUND"
            port.ensure_sheet_layer(r_lay, 0.13, "Continuous", sh["bg_rgb"])
            bg_box = [[0.0, 0.0], [pw * sc, 0.0], [pw * sc, ph * sc], [0.0, ph * sc]]
            port.add_geometry(r_lay, [{"kind": "hatch", "paths": [bg_box], "solid": True, "rgb": sh["bg_rgb"]}], root, (sx, sy))

        # Raster underlays as PictureFrames in Model Space slot
        for r_item in sh.get("rasters", []):
            rp = r_item.get("path", "")
            if rp and os.path.isfile(rp):
                bx = r_item["box_mm"]
                r_lay = f"{root}::{cats_cfg['RASTER']['rhino_layer']}::{r_item.get('layer', 'A-RASTER-IMAGE')}"
                port.ensure_sheet_layer(r_lay, 0.13, "Continuous", None)
                port.add_picture_frame(r_lay, rp, [sx + bx[0] * sc, sy + bx[1] * sc, sx + bx[2] * sc, sy + bx[3] * sc], root)

        # All 6 categories
        for cat in CAT.CATEGORIES:
            rname = cats_cfg.get(cat, {}).get("rhino_layer", cat)
            items = sh["categories"][cat]
            counts_all[name][cat] = len(items)
            if not items:
                port.ensure_sheet_layer(f"{root}::{rname}", 0.25, "Continuous", None)
                continue
            by_lay = {}
            for it in items:
                sub = f"{root}::{rname}::{it['layer']}" if cat in ("DRAWING", "ANNOTATION") else f"{root}::{rname}"
                by_lay.setdefault(sub, []).append(it)
            for lpath, group in by_lay.items():
                first = group[0]
                port.ensure_sheet_layer(lpath, first.get("lw_mm", 0.25), first.get("linetype", "Continuous"), first.get("rgb"))
                port.add_geometry(lpath, group, root, (sx, sy))

        tab = port.create_layout_tab(f"3BODY {name}", sh["paper_mm"], sc, [sx + pw * sc / 2, sy + ph * sc / 2],
                                     root, keep_active=keep_layout_active)
        tabs.append(tab)

    pdf_out = port.export_layout_pdf(tabs, export_pdf) if export_pdf else None
    return {"ok": True, "sheets": [s["name"] for s in plan["_extracted"]], "slots": slots,
            "layer_counts": counts_all, "layout_tabs": tabs, "pdf": pdf_out}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("plan", help="Plan non-overlapping Model Space slots for DXF sheets")
    p1.add_argument("dxfs", nargs="+")
    p2 = sub.add_parser("snippet", help="Print 1-call Rhino run_python snippet to materialize sheets")
    p2.add_argument("dxfs", nargs="+"); p2.add_argument("--pdf", default=None)
    args = ap.parse_args(argv)
    if args.cmd == "plan":
        res = plan_sheets(args.dxfs)
        res.pop("_extracted", None)
        print(json.dumps(res, ensure_ascii=False))
        return 0
    paths = [str(Path(p).resolve()) for p in args.dxfs]
    pdf_arg = repr(str(Path(args.pdf).resolve())) if args.pdf else "None"
    print(f"import sys; sys.dont_write_bytecode = True; sys.path.insert(0, {HERE!r})\n"
          f"import rhino_sheet\nresult = rhino_sheet.materialize(__rhino_doc__, {paths!r}, export_pdf={pdf_arg})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
