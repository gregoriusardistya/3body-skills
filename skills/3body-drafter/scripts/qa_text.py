"""qa_text.py file.dxf [--json] - finds text colliding with text or with drawing lines (the 'tulisan nabrak' defect). Exit 1 on FAIL.
FAIL: two texts overlap or touch without clearance; or a non-leader, non-hatch line crosses a text box; or another note's leader crosses a text box.
WARN: text sits over hatch lines. Supports rotated TEXT and MTEXT; uses chosen font metrics when available."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="qa_text.py file.dxf [--json]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import argparse, json, ezdxf
from shapely import affinity
from shapely.geometry import Point, box, LineString
from shapely.strtree import STRtree
import stylekit as SK

SKIP = {"A-ANNO-BREAK", "A-SHEET", "A-SHEET-THIN", "A-GRID", "A-ANNO-TEXT", "A-ANNO-DIM", "A-ANNO-SYMB", "A-ANNO-TAG"}
HATCHL = {"A-HATCH"}

def _text_width(doc, e, s, h, bold):
    try:
        sname = e.dxf.get("style", "Standard")
        font = doc.styles.get(sname).dxf.font if sname in doc.styles else ""
        fpath = SK.path_for(font) or SK.face(bold)
        return SK.width(s, fpath, h / SK.cap(fpath))
    except Exception:
        return len(s) * h * (0.7 if bold else 0.62)

def _placed_box(x, y, w, h, ha, va, rot):
    x0 = x - (w / 2 if ha in (1, 4) else w if ha == 2 else 0.0)
    y0 = y - (0.5 * h if (va == 2 or ha == 4) else (h if va == 3 else 0.0))
    b = box(x0, y0 - 0.15 * h, x0 + w, y0 + 1.0 * h)
    return affinity.rotate(b, rot, origin=(x, y)) if abs(rot) > 1e-3 else b

def text_boxes(msp, doc=None):
    doc = doc or msp.doc
    out = []
    for e in msp.query("TEXT MTEXT"):
        if e.dxftype() == "TEXT":
            h = e.dxf.height; s = e.dxf.text; bold = "BOLD" in (e.dxf.get("style", "") or "").upper()
            w = _text_width(doc, e, s, h, bold); ha = e.dxf.get("halign", 0); va = e.dxf.get("valign", 0)
            p = e.dxf.align_point if (ha or va) else e.dxf.insert; rot = e.dxf.get("rotation", 0.0)
            out.append((_placed_box(p.x, p.y, w, h, ha, va, rot), s, e.dxf.layer, h))
        else:
            h = e.dxf.char_height; s = e.plain_text().replace("\n", " "); ap = e.dxf.get("attachment_point", 1)
            ha = {1: 0, 2: 1, 3: 2}[(ap - 1) % 3 + 1]; va = {0: 3, 1: 2, 2: 1}[(ap - 1) // 3]
            w = _text_width(doc, e, s, h, False); rot = e.dxf.get("rotation", 0.0)
            out.append((_placed_box(e.dxf.insert.x, e.dxf.insert.y, w, h, ha, va, rot), s, e.dxf.layer, h))
    return out

def segs(msp):
    for e in msp:
        L = e.dxf.layer
        if L in SKIP: continue
        if e.dxftype() == "LINE": yield LineString([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]), L
        elif e.dxftype() == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in e.get_points()]
            if e.closed: pts.append(pts[0])
            if len(pts) > 1: yield LineString(pts), L

def run(path):
    doc = ezdxf.readfile(path); msp = doc.modelspace(); tb = text_boxes(msp, doc); fails, warns = [], []
    for i in range(len(tb)):
        for j in range(i + 1, len(tb)):
            a, b = tb[i][0], tb[j][0]; cap_sz = min(tb[i][3], tb[j][3])
            if a.intersects(b) and a.intersection(b).area > 0.08 * min(a.area, b.area):
                fails.append(f"text/text: '{tb[i][1][:30]}' x '{tb[j][1][:30]}'")
            elif a.distance(b) < 0.05 * cap_sz:
                fails.append(f"text/gap: '{tb[i][1][:30]}' touches '{tb[j][1][:30]}'")
    lines = list(segs(msp)); geoms = [g for g, _ in lines]; tree = STRtree(geoms) if geoms else None
    for b, s, lay, _h in tb:
        minx, miny, maxx, maxy = b.bounds
        core = box(minx, miny + 0.25 * (maxy - miny), maxx, maxy - 0.1 * (maxy - miny))
        hit_h = 0
        for k in (tree.query(core) if tree else []):
            g, L = lines[k]
            if not g.intersects(core): continue
            if L in HATCHL: hit_h += 1
            elif L == "A-ANNO-LEAD":
                if _crosses_through(g, core): fails.append(f"leader/text: '{s[:30]}' crossed by a leader")
            else: fails.append(f"{L}/text: '{s[:30]}' crossed by {L} line")
        if hit_h > 2: warns.append(f"hatch/text: '{s[:30]}' over hatch ({hit_h} lines)")
    floor = SK.TEXT["floor"]; S = float(doc.header.get("$LTSCALE", 1))
    for e in msp.query("TEXT MTEXT"):
        h = e.dxf.height if e.dxftype() == "TEXT" else e.dxf.char_height
        txt = e.dxf.text if e.dxftype() == "TEXT" else e.plain_text()
        if h / S < floor - 1e-6: fails.append(f"text size: '{txt[:30]}' is {h / S:.2f} mm on paper (<{floor})")
    leads = [(g, L) for g, L in lines if L == "A-ANNO-LEAD"]
    for i in range(len(leads)):
        for j in range(i + 1, len(leads)):
            a, b = leads[i][0], leads[j][0]
            if a.crosses(b) or (a.intersects(b) and not a.touches(b)): fails.append("leader/leader: two leaders intersect")
    for g, _ in leads:
        for b, s, lay, _h in tb:
            if lay == "A-ANNO-TEXT" and g.intersects(b.buffer(-0.02)) and _crosses_through(g, b):
                fails.append(f"leader/text: leader passes through '{s[:30]}'")
    return sorted(set(fails)), sorted(set(warns))

def _crosses_through(g, core):
    c = list(g.coords); return not (core.contains(Point(c[0])) or core.contains(Point(c[-1])))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dxf"); ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    f, w = run(args.dxf)
    if args.json:
        print(json.dumps({"ok": not f, "fails": f, "warns": w}))
    else:
        print("FAIL" if f else "PASS", len(f), "collisions,", len(w), "warnings")
        for x in f[:40]: print("  FAIL", x)
        for x in w[:10]: print("  WARN", x)
    sys.exit(1 if f else 0)
