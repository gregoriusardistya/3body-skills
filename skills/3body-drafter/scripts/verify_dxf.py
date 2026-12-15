"""verify_dxf.py <file.dxf> [--hangers-plumb] [--kind <type>] [--mode working|presentation] [--check-composition] [--json] - hard checks before delivery.
Exit code 1 on any FAIL. Checks: layers defined, entities inside frame or paper, text >= 2.5 mm paper,
title block fields (when framed), plumb hanger lines, dimension values vs measured, linetype conventions,
scale/drawing completeness, and sheet composition coverage."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="verify_dxf.py file.dxf [--hangers-plumb] [--kind <type>] [--mode working|presentation] [--check-composition] [--json]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import argparse, json, re, ezdxf
from ezdxf import bbox
import stylekit as SK

_HIDDEN_LTS = {"DASHED", "DASHED2", "DASHEDX2", "HIDDEN", "HIDDEN2", "HIDDENX2", "DOT", "DOT2"}
_CENTER_LTS = {"CENTER", "CENTER2", "CENTERX2", "DASHDOT", "DASHDOT2", "DASHDOTX2"}

def _resolved_lt(e, layer_lts):
    lt = (e.dxf.get("linetype", "BYLAYER") or "BYLAYER").upper()
    if lt in ("BYLAYER", "BYBLOCK"):
        lt = layer_lts.get(e.dxf.layer, "CONTINUOUS").upper()
    return lt

def _check_fundamentals(d, m, S, kind, mode, bx0, by0, bx1, by1, check_comp):
    fails = []
    layer_lts = {l.dxf.name: (l.dxf.linetype or "Continuous") for l in d.layers}
    ents = list(m)
    layers_used = {e.dxf.layer for e in ents}
    if kind:
        for e in ents:
            if e.dxftype() in ("TEXT", "MTEXT", "HATCH", "SOLID", "POINT"): continue
            lay = e.dxf.layer.upper()
            lt = _resolved_lt(e, layer_lts)
            if lay.startswith("A-HIDD") and lt not in _HIDDEN_LTS:
                fails.append(f"linetype convention: {e.dxf.layer} entity uses '{lt}', expected dashed/hidden")
                break
            if lay.startswith("A-GRID") and lt not in _CENTER_LTS:
                fails.append(f"linetype convention: {e.dxf.layer} entity uses '{lt}', expected CENTER/DASHDOT")
                break
        chk = (SK.STD.get("drawing_checklists") or {}).get(kind, {})
        typ = chk.get("typical_scales") or []
        if typ and (S > max(typ) * 2.0 + 1e-6 or S < min(typ) / 2.0 - 1e-6):
            fails.append(f"scale 1:{S:g} outside typical range {typ} for kind='{kind}'")
        has_cut = any(l.startswith(("A-STRC-CONC", "A-STRC-TIMB", "A-STRC-STEL")) for l in layers_used)
        has_vis = any(l.startswith(("A-STRC-EDGE", "A-VIEW-BEYOND", "A-FINI-")) for l in layers_used)
        has_hatch = any(e.dxf.layer.startswith("A-HATCH") or e.dxftype() == "HATCH" for e in ents)
        has_dim = any(e.dxftype() == "DIMENSION" or e.dxf.layer == "A-ANNO-DIM" for e in ents)
        has_note = any(l in ("A-ANNO-LEAD", "A-ANNO-TAG", "A-ANNO-TEXT") for l in layers_used)
        has_ground = ("A-STRC-GROUND" in layers_used) or ("A-ANNO-SYMB" in layers_used) or any(
            re.search(r"(?:^|\s)(?:[+\-\u00b1]\d|EL\.?\s*\d|GL\b)", (e.dxf.text if e.dxftype() == "TEXT" else e.plain_text()))
            for e in ents if e.dxftype() in ("TEXT", "MTEXT"))
        if kind == "detail":
            if not has_cut: fails.append("detail checklist: missing cut profile linework (A-STRC-*)")
            if not has_hatch: fails.append("detail checklist: missing material hatch (A-HATCH / HATCH)")
            if mode == "working" and not has_dim: fails.append("detail checklist: missing dimensions (DIMENSION / A-ANNO-DIM)")
            if not has_note: fails.append("detail checklist: missing margin notes or tags (A-ANNO-LEAD/TAG/TEXT)")
        elif kind == "plan":
            if not has_cut: fails.append("plan checklist: missing heavy cut walls/columns (A-STRC-*)")
            if mode == "working" and not has_dim: fails.append("plan working checklist: missing exterior dimensions (DIMENSION / A-ANNO-DIM)")
            if mode == "working" and not any(l in ("A-ANNO-SYMB", "A-ANNO-TEXT") for l in layers_used):
                fails.append("plan working checklist: missing grid/level symbols or room labels")
        elif kind == "section":
            if not has_cut: fails.append("section checklist: missing vertical cut profile (A-STRC-*)")
            if not has_ground: fails.append("section checklist: missing ground line (A-STRC-GROUND) or level markers")
        elif kind == "elevation":
            if not has_vis: fails.append("elevation checklist: missing visible facade linework (A-STRC-EDGE/A-VIEW-BEYOND/A-FINI-*)")
            if not has_ground: fails.append("elevation checklist: missing ground line (A-STRC-GROUND) or level markers")
            if any(l in ("A-STRC-CONC", "A-STRC-TIMB") for l in layers_used):
                fails.append("elevation checklist: cut-profile layers (A-STRC-CONC/TIMB) found on elevation")
    if check_comp and bx0 is not None and (bx1 - bx0) > 0 and (by1 - by0) > 0:
        comp = (SK.STD.get("sheet_composition") or {}).get(mode or "working", {})
        lo, hi = comp.get("drawing_coverage_bounds", [0.04, 0.95])
        draw_ents = [e for e in ents if not e.dxf.layer.startswith(("A-SHEET", "A-TITLE", "A-BG", "A-RASTER", "A-ANNO-"))]
        if not draw_ents:
            draw_ents = [e for e in ents if not e.dxf.layer.startswith(("A-SHEET", "A-TITLE", "A-BG", "A-RASTER"))]
        if draw_ents:
            try:
                dbb = bbox.extents(draw_ents)
                if dbb.has_data:
                    cov = (dbb.size.x * dbb.size.y) / ((bx1 - bx0) * (by1 - by0))
                    if cov < lo or cov > hi:
                        fails.append(f"sheet composition coverage {cov:.2f} outside {mode or 'working'} bounds [{lo}, {hi}]")
            except Exception: pass
    return fails

def verify(path, hangers_plumb=False, kind=None, mode=None, check_composition=False):
    d = ezdxf.readfile(path); m = d.modelspace(); fails = []; S = float(d.header.get("$LTSCALE", 1)) or 1.0
    defined = {l.dxf.name for l in d.layers}
    for e in m:
        if e.dxf.layer not in defined: fails.append(f"entity on undefined layer {e.dxf.layer}")
    fr = [e for e in m if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "A-SHEET"]
    fmode = d.header.custom_vars.get("3B_FRAME") or ""
    ours = fmode == "" or fmode in ("iso5457", "office")
    bx0 = by0 = bx1 = by1 = None
    if ours:
        if not fr: fails.append("no sheet frame on A-SHEET")
        else:
            xs = [p[0] for e in fr for p in e.get_points()]; ys = [p[1] for e in fr for p in e.get_points()]
            bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    else:
        paper_var = d.header.custom_vars.get("3B_PAPER")
        if paper_var:
            pw, ph = map(float, paper_var.split("x"))
            bx0, by0, bx1, by1 = 0.0, 0.0, pw * S, ph * S
    if bx0 is not None:
        tol = 1.0 * S if not ours else 1.0
        for e in m:
            if e.dxf.layer.startswith(("A-SHEET", "A-BG")): continue
            try:
                bb = bbox.extents([e])
                if bb.has_data and (bb.extmin.x < bx0 - tol or bb.extmax.x > bx1 + tol or bb.extmin.y < by0 - tol or bb.extmax.y > by1 + tol):
                    fails.append(f"outside frame: {e.dxftype()} on {e.dxf.layer} at {tuple(round(v) for v in bb.center)}")
            except Exception: pass
    need = {"OWNER", "TITLE", "SCALE", "STATUS", "REV", "SHEET", "DRAWING NO"}
    txt = " ".join(e.dxf.text for e in m if e.dxftype() == "TEXT")
    for k in need if ours else ():
        if k not in txt.upper(): fails.append(f"title block field missing: {k}")
    for e in m:
        if e.dxftype() not in ("TEXT", "MTEXT"): continue
        mm = (e.dxf.height if e.dxftype() == "TEXT" else e.dxf.char_height) / S
        if mm < SK.TEXT["floor"] - 1e-6:
            t_s = e.dxf.get("text", "") if e.dxftype() == "TEXT" else e.plain_text()
            fails.append(f"text too small ({mm:.2f} mm): {t_s[:30]}")
    if hangers_plumb:
        for e in m:
            if e.dxftype() == "LINE" and e.dxf.layer == "A-STRC-INSERT":
                dx = abs(e.dxf.end.x - e.dxf.start.x); dy = abs(e.dxf.end.y - e.dxf.start.y)
                if dy > 200 and dx > 0.5: fails.append(f"hanger not plumb: dx={dx:.1f} dy={dy:.1f}")
    for e in m:
        if e.dxftype() == "DIMENSION":
            try:
                meas = e.get_measurement(); lbl = (e.dxf.text or "").strip()
                if lbl in ("", "<>") and meas <= 0: fails.append("dimension with non-positive measurement")
                elif lbl and "<>" not in lbl:
                    cleaned = re.sub(r"[^\d.\-]", "", lbl)
                    if cleaned:
                        val = float(cleaned)
                        if abs(val - meas) > max(1.0, 0.01 * abs(meas)):
                            fails.append(f"dimension override '{lbl}' != measured {meas:.1f}")
            except Exception: pass
    eff_kind = (kind or d.header.custom_vars.get("3B_KIND") or "").strip().lower() or None
    raw_mode = d.header.custom_vars.get("3B_MODE") or ""
    eff_mode = (mode or raw_mode or "working").strip().lower()
    if eff_kind or check_composition or raw_mode:
        fails.extend(_check_fundamentals(d, m, S, eff_kind, eff_mode, bx0, by0, bx1, by1, bool(check_composition or raw_mode)))
    return fails

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf"); ap.add_argument("--hangers-plumb", action="store_true")
    ap.add_argument("--kind", default=None, help="drawing type: site|plan|roof|section|elevation|detail|axonometric")
    ap.add_argument("--mode", default=None, choices=["working", "presentation"], help="sheet discipline mode")
    ap.add_argument("--check-composition", action="store_true", help="enforce sheet_composition coverage bounds")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    fails = verify(args.dxf, hangers_plumb=args.hangers_plumb, kind=args.kind, mode=args.mode, check_composition=args.check_composition)
    if args.json: print(json.dumps({"ok": not fails, "fails": fails}))
    else: print("FAIL" if fails else "PASS", len(fails)); [print(" ", x) for x in fails]
    sys.exit(1 if fails else 0)
