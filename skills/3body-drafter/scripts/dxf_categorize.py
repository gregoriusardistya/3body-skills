"""dxf_categorize.py - classify DXF entities into 6 canonical categories and normalize linework to clean polylines.
Categories (from standard.json element_categories): PAPER | RASTER | HATCH | DRAWING | ANNOTATION | TEXT.
Usage: dxf_categorize.py input.dxf [-o out.dxf] [--no-polylines] [--spec spec.json] [--dry-run] [--json]"""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="dxf_categorize.py input.dxf [-o out.dxf] [--no-polylines] [--spec spec.json] [--dry-run] [--json]",
                            description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])

import argparse, json, math, os, re
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dxfkit
import stylekit as SK

CATEGORIES = ("PAPER", "RASTER", "HATCH", "DRAWING", "ANNOTATION", "TEXT")
_CAT_ORDER = ("PAPER", "RASTER", "TEXT", "ANNOTATION", "HATCH", "DRAWING")

_RHINO_2D_MAP = {
    "cut": "A-STRC-CONC",
    "ground": "A-STRC-GROUND",
    "grade": "A-STRC-GROUND",
    "silhouette": "A-STRC-SIL",
    "visible": "A-STRC-EDGE",
    "near": "A-STRC-EDGE",
    "mid": "A-STRC-CREASE",
    "far": "A-VIEW-BEYOND",
    "beyond": "A-VIEW-BEYOND",
    "hidden": "A-HIDD",
    "overhead": "A-HIDD-OVERHEAD",
    "above": "A-HIDD-OVERHEAD",
    "link": "A-HIDD",
    "hatch": "A-HATCH",
    "raster": "A-RASTER-IMAGE",
    "cutplane": "A-ANNO-CUT",
    "sectionline": "A-ANNO-CUT",
}

def _cats_data():
    return SK.STD.get("element_categories") or {}

def _canonical_by_layer(raw_layer):
    low = (raw_layer or "").strip().lower()
    up = (raw_layer or "").strip().upper()
    cats = _cats_data()
    # 1. Exact prefix match on standard A-* / X-ACC-* layers
    for cat in _CAT_ORDER:
        cfg = cats.get(cat, {})
        for pre in cfg.get("dxf_prefixes", ()):
            if up.startswith(pre.upper()):
                return cat, up
    # 2. Rhino drawkit / Make2D layer conventions (supports ::, /, or DXF-escaped $)
    parts = [p.strip().lower() for p in re.split(r"::|/|\$", low) if p.strip()]
    if parts:
        tail = parts[-1]
        if tail in _RHINO_2D_MAP:
            target = _RHINO_2D_MAP[tail]
            cat = next((c for c in _CAT_ORDER if any(target.startswith(p) for p in cats.get(c, {}).get("dxf_prefixes", ()))), "DRAWING")
            return cat, target
        if "make2d" in parts:
            if "hidden" in parts:
                return "DRAWING", "A-HIDD"
            if "cut" in parts or "section" in parts:
                return "DRAWING", "A-STRC-CONC"
            return "DRAWING", "A-STRC-EDGE"
        if any(k in parts for k in ("01_paper", "paper", "sheet", "kop", "title")):
            return "PAPER", "A-TITLE" if "title" in parts or "kop" in parts else "A-SHEET"
        if any(k in parts for k in ("02_raster", "raster", "bg", "background")):
            return "RASTER", "A-BG-GROUND" if "bg" in parts or "background" in parts else "A-RASTER-IMAGE"
        if any(k in parts for k in ("03_hatch", "hatch")):
            return "HATCH", "A-HATCH"
        if any(k in parts for k in ("06_text", "text")):
            return "TEXT", "A-ANNO-TEXT"
        if any(k in parts for k in ("05_annotation", "anno", "annotation", "dim")):
            return "ANNOTATION", "A-ANNO-DIM" if "dim" in parts else "A-ANNO-SYMB"
    # 3. Keyword fallback from standard.json
    for cat in _CAT_ORDER:
        cfg = cats.get(cat, {})
        for kw in cfg.get("keywords", ()):
            if kw in low:
                return cat, cfg.get("default_layer", "A-STRC-EDGE")
    return "DRAWING", cats.get("DRAWING", {}).get("default_layer", "A-STRC-EDGE")

def classify_entity(entity, raw_layer=None):
    """Return (category, canonical_layer) for an ezdxf entity."""
    t = entity.dxftype()
    layer = raw_layer if raw_layer is not None else entity.dxf.layer
    if t in ("TEXT", "MTEXT"):
        return "TEXT", "A-ANNO-TEXT"
    if t == "DIMENSION":
        return "ANNOTATION", "A-ANNO-DIM"
    if t in ("LEADER", "MLEADER"):
        return "ANNOTATION", "A-ANNO-LEAD"
    if t in ("IMAGE", "WIPEOUT"):
        return "RASTER", "A-RASTER-IMAGE"
    if t == "HATCH":
        cat, lay = _canonical_by_layer(layer)
        if cat in ("PAPER", "ANNOTATION"):
            return cat, lay
        if (layer or "").strip().upper().startswith(("A-STRC-", "A-FINI-", "A-MEP-")) and bool(getattr(entity.dxf, "solid_fill", False)):
            return cat, lay
        return "HATCH", "A-HATCH"
    return _canonical_by_layer(layer)

def _style_key(e):
    return (e.dxf.layer, e.dxf.get("lineweight", -1), e.dxf.get("linetype", "BYLAYER"),
            e.dxf.get("color", 256), e.dxf.get("true_color", 0))

def _copy_attribs(e):
    att = {"layer": e.dxf.layer}
    for k in ("color", "lineweight", "linetype", "true_color"):
        if e.dxf.hasattr(k):
            att[k] = e.dxf.get(k)
    return att

def _to_lwpolyline_pts(e, flatten_tol):
    from ezdxf import path as ezpath
    t = e.dxftype()
    if t == "LINE":
        return [[(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]], False
    if t == "LWPOLYLINE":
        pts = [(p[0], p[1]) for p in e.get_points()]
        return ([pts] if len(pts) >= 2 else []), bool(e.closed)
    p = ezpath.make_path(e)
    out = []
    closed = bool(getattr(e, "closed", False))
    for sp in p.sub_paths():
        pts = [(v.x, v.y) for v in sp.flattening(flatten_tol)]
        if len(pts) >= 2:
            out.append(pts)
            closed = closed or bool(sp.is_closed)
    return out, closed

def _pt_key(p, tol):
    s = max(tol, 1e-6)
    return (round(p[0] / s), round(p[1] / s))

def _poly_sig(pts, closed, tol):
    ks = tuple(_pt_key(p, tol) for p in pts)
    return (closed, min(ks, ks[::-1]))

def normalize_polylines(doc, flatten_tol=0.05, join_tol=0.5, dedup=True):
    """Convert DRAWING/HATCH lines/arcs/splines to LWPOLYLINE, join touching open chains, and deduplicate."""
    msp = doc.modelspace()
    targets = []
    for e in list(msp):
        cat, _ = classify_entity(e)
        if cat in ("DRAWING", "HATCH") and e.dxftype() in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "ELLIPSE", "SPLINE"):
            if e.dxftype() == "LWPOLYLINE" and any(abs(p[4]) > 1e-6 for p in e.get_points("xyseb")):
                continue   # preserve true arc bulges
            targets.append(e)
    buckets = {}
    for e in targets:
        pts_list, closed = _to_lwpolyline_pts(e, flatten_tol)
        att = _copy_attribs(e)
        key = _style_key(e)
        for pts in pts_list:
            buckets.setdefault(key, []).append((pts, closed, att))
        msp.delete_entity(e)

    joined = 0
    deduped = 0
    for _key, items in buckets.items():
        att = items[0][2]
        if dedup:
            unique_items = []
            pre_seen = set()
            for pts, cl, p_att in items:
                sig = _poly_sig(pts, cl, flatten_tol)
                if sig in pre_seen:
                    deduped += 1
                    continue
                pre_seen.add(sig)
                unique_items.append((pts, cl, p_att))
            items = unique_items
        open_chains = [list(pts) for pts, cl, _ in items if not cl]
        closed_items = [(pts, p_att) for pts, cl, p_att in items if cl]
        # Greedy chain merge on shared endpoints
        merged = True
        while merged and len(open_chains) > 1:
            merged = False
            i = 0
            while i < len(open_chains):
                cur = open_chains[i]
                hit = None
                for j in range(i + 1, len(open_chains)):
                    other = open_chains[j]
                    if math.dist(cur[-1], other[0]) <= join_tol:
                        hit = (j, cur + other[1:])
                    elif math.dist(cur[-1], other[-1]) <= join_tol:
                        hit = (j, cur + list(reversed(other[:-1])))
                    elif math.dist(cur[0], other[-1]) <= join_tol:
                        hit = (j, other + cur[1:])
                    elif math.dist(cur[0], other[0]) <= join_tol:
                        hit = (j, list(reversed(other[1:])) + cur)
                    if hit:
                        break
                if hit:
                    j, comb = hit
                    open_chains[i] = comb
                    open_chains.pop(j)
                    joined += 1
                    merged = True
                    break
                i += 1
        final = []
        for ch in open_chains:
            is_cl = len(ch) >= 3 and math.dist(ch[0], ch[-1]) <= join_tol
            if is_cl:
                ch = ch[:-1]
            final.append((ch, is_cl, att))
        for pts, c_att in closed_items:
            final.append((pts, True, c_att))
        seen = set()
        for pts, cl, p_att in final:
            if dedup:
                sig = _poly_sig(pts, cl, flatten_tol)
                if sig in seen:
                    deduped += 1
                    continue
                seen.add(sig)
            msp.add_lwpolyline(pts, close=cl, dxfattribs=p_att)
    return joined, deduped

def categorize_dxf(in_path, out_path=None, polylines=True, spec=None, dry_run=False):
    """Classify entities into the 6 canonical categories, optionally normalize polylines, and save."""
    import ezdxf
    doc = ezdxf.readfile(str(in_path))
    msp = doc.modelspace()
    scale = float(doc.header.get("$LTSCALE", 1.0)) or 1.0
    paper_var = doc.header.custom_vars.get("3B_PAPER")
    paper_mm = list(map(float, paper_var.split("x"))) if paper_var else None
    size_tag = "A2"
    if paper_mm:
        for nm, (w, h) in dxfkit.SIZES.items():
            if (abs(paper_mm[0] - w) < 2 and abs(paper_mm[1] - h) < 2) or (abs(paper_mm[0] - h) < 2 and abs(paper_mm[1] - w) < 2):
                size_tag = nm
                break
    layer_defs = dxfkit.layers_for(size_tag)
    if spec and (spec.get("style") or {}).get("font"):
        SK.set_font(spec["style"]["font"], spec.get("assets"))
        SK.apply_font(doc)

    remapped = {}
    for e in msp:
        raw_layer = e.dxf.layer
        cat, target_layer = classify_entity(e, raw_layer)
        if target_layer != raw_layer:
            remapped[raw_layer] = target_layer
            e.dxf.layer = target_layer
        if target_layer not in doc.layers:
            c, w, lt = layer_defs.get(target_layer, (7, dxfkit.lw(0.25)["lineweight"], "Continuous"))
            doc.layers.add(target_layer, color=c, lineweight=w, linetype=lt)

    joined, deduped = (0, 0)
    if polylines:
        joined, deduped = normalize_polylines(doc)

    counts = {c: 0 for c in CATEGORIES}
    for e in msp:
        cat, _ = classify_entity(e)
        counts[cat] += 1

    dxfkit.stack_order(doc)
    dest = str(out_path or in_path)
    if not dry_run:
        doc.saveas(dest)
    return {
        "ok": True,
        "in": str(in_path),
        "out": dest,
        "dry_run": dry_run,
        "paper_mm": paper_mm,
        "scale": scale,
        "categories": counts,
        "remapped_layers": remapped,
        "joined": joined,
        "deduped": deduped,
        "warnings": [],
    }

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="Input DXF file")
    ap.add_argument("-o", "--out", help="Output DXF path (default: overwrite input)")
    ap.add_argument("--no-polylines", action="store_true", help="Skip polyline conversion/joining")
    ap.add_argument("--spec", help="Optional spec.json path")
    ap.add_argument("--dry-run", action="store_true", help="Classify and report without writing output")
    ap.add_argument("--json", action="store_true", help="Print JSON report")
    args = ap.parse_args(argv)
    spec = None
    if args.spec:
        try:
            spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(json.dumps({"ok": False, "error": f"cannot read --spec: {exc}"}))
            return 2
    try:
        res = categorize_dxf(args.input, out_path=args.out, polylines=not args.no_polylines,
                             spec=spec, dry_run=args.dry_run)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    if args.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        print("OK" if not args.dry_run else "DRY-RUN", res["categories"],
              f"joined={res['joined']} deduped={res['deduped']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
