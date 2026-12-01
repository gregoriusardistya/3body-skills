"""qa_text.py file.dxf - finds text colliding with text or with drawing lines (the 'tulisan nabrak' defect). Exit 1 on FAIL.
FAIL: two texts overlap; or a non-leader, non-hatch line crosses a text box; or another note's leader crosses a text box.
WARN: text sits over hatch lines. Boxes are estimated (width ~0.62*h per char, 0.7 bold); rotated text skipped."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="qa_text.py file.dxf", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import sys, ezdxf
from shapely.geometry import box, LineString
from shapely.strtree import STRtree
SKIP = {"A-ANNO-BREAK", "A-SHEET", "A-SHEET-THIN", "A-GRID", "A-ANNO-TEXT", "A-ANNO-DIM", "A-ANNO-SYMB", "A-ANNO-TAG"}
HATCHL = {"A-HATCH"}

def text_boxes(msp):
    out = []
    for e in msp.query("TEXT"):
        if abs(e.dxf.get("rotation", 0)) > 1: continue
        h = e.dxf.height; s = e.dxf.text; w = len(s) * h * (0.7 if "BOLD" in (e.dxf.get("style", "") or "").upper() else 0.62)
        ha = e.dxf.get("halign", 0); p = e.dxf.align_point if ha else e.dxf.insert; x, y = p.x, p.y
        x0 = x - (w / 2 if ha in (1, 4) else w if ha == 2 else 0)
        out.append((box(x0, y - 0.15 * h, x0 + w, y + 1.0 * h), s, e.dxf.layer))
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
    doc = ezdxf.readfile(path); msp = doc.modelspace(); tb = text_boxes(msp); fails, warns = [], []
    for i in range(len(tb)):
        for j in range(i + 1, len(tb)):
            a, b = tb[i][0], tb[j][0]
            if a.intersects(b) and a.intersection(b).area > 0.08 * min(a.area, b.area): fails.append(f"text/text: '{tb[i][1][:30]}' x '{tb[j][1][:30]}'")
    lines = list(segs(msp)); geoms = [g for g, _ in lines]; tree = STRtree(geoms) if geoms else None
    for b, s, lay in tb:
        core = box(b.bounds[0], b.bounds[1] + 0.25 * (b.bounds[3] - b.bounds[1]), b.bounds[2], b.bounds[3] - 0.1 * (b.bounds[3] - b.bounds[1]))
        hit_h = 0
        for k in (tree.query(core) if tree else []):
            g, L = lines[k]
            if not g.intersects(core): continue
            if L in HATCHL: hit_h += 1
            elif L == "A-ANNO-LEAD":
                if _crosses_through(g, core): fails.append(f"leader/text: '{s[:30]}' crossed by a leader")
            else: fails.append(f"{L}/text: '{s[:30]}' crossed by {L} line")
        if hit_h > 2: warns.append(f"hatch/text: '{s[:30]}' over hatch ({hit_h} lines)")
    # min text size (paper mm = height / scale): ISO 3098 min 1.8, office 2.5
    S = float(doc.header.get("$LTSCALE", 1))
    for e in msp.query("TEXT"):
        if e.dxf.layer in ("A-TITLE-TEXT",) and e.dxf.height / S >= 1.99: continue
        if e.dxf.height / S < 2.0 - 1e-6: fails.append(f"text size: '{e.dxf.text[:30]}' is {e.dxf.height / S:.2f} mm on paper (<2.0)")
    # leaders: pairwise crossing, and leader through ANY text box of another note (full-length test, not only endpoints)
    leads = [(g, L) for g, L in lines if L == "A-ANNO-LEAD"]
    for i in range(len(leads)):
        for j in range(i + 1, len(leads)):
            a, b = leads[i][0], leads[j][0]
            if a.crosses(b) or (a.intersects(b) and not a.touches(b)): fails.append("leader/leader: two leaders intersect")
    for g, _ in leads:
        for b, s, lay in tb:
            if lay == "A-ANNO-TEXT" and g.intersects(b.buffer(-0.02 * 1)) and _crosses_through(g, b):
                fails.append(f"leader/text: leader passes through '{s[:30]}'")
    return sorted(set(fails)), sorted(set(warns))

def _crosses_through(g, core):
    """True if the line enters AND leaves the box (passes through), i.e. neither endpoint lies inside it."""
    from shapely.geometry import Point
    c = list(g.coords); return not (core.contains(Point(c[0])) or core.contains(Point(c[-1])))

if __name__ == "__main__":
    f, w = run(sys.argv[1]); print("FAIL" if f else "PASS", len(f), "collisions,", len(w), "warnings")
    for x in f[:40]: print("  FAIL", x)
    for x in w[:10]: print("  WARN", x)
    sys.exit(1 if f else 0)
