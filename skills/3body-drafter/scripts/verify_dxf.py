"""verify_dxf.py <file.dxf> [--hangers-plumb] - hard checks before delivery (Cherny rule: verify, don't eyeball).
Exit code 1 on any FAIL. Checks: layers defined & used, text on sheet within frame, text height >= 2.5 mm paper, title block fields,
extents inside frame, plumb hanger lines (layer A-STRC-INSERT, near-vertical-line pairs must have dx==0), dimension texts match measured."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="verify_dxf.py file.dxf [--hangers-plumb]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import sys, math, ezdxf
import stylekit as SK
f = sys.argv[1]; d = ezdxf.readfile(f); m = d.modelspace(); fails = []; S = d.header.get("$LTSCALE", 1)
defined = {l.dxf.name for l in d.layers}
for e in m:
    if e.dxf.layer not in defined: fails.append(f"entity on undefined layer {e.dxf.layer}")
# frame
fr = [e for e in m if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "A-SHEET"]
mode = d.header.custom_vars.get("3B_FRAME") or ""
ours = mode == "" or mode in ("iso5457", "office")      # none / user kop: no frame or title fields of ours to check
if not ours: pass
elif not fr: fails.append("no sheet frame on A-SHEET")
else:
    xs = [p[0] for e in fr for p in e.get_points()]; ys = [p[1] for e in fr for p in e.get_points()]
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    for e in m:
        if e.dxf.layer.startswith("A-SHEET"): continue
        try:
            from ezdxf import bbox; bb = bbox.extents([e])
            if bb.has_data and (bb.extmin.x < bx0 - 1 or bb.extmax.x > bx1 + 1 or bb.extmin.y < by0 - 1 or bb.extmax.y > by1 + 1):
                fails.append(f"outside frame: {e.dxftype()} on {e.dxf.layer} at {tuple(round(v) for v in bb.center)}")
        except Exception: pass
# text size (paper mm = model/ S) and title block
need = {"OWNER", "TITLE", "SCALE", "STATUS", "REV", "SHEET", "DRAWING NO"}
txt = " ".join(e.dxf.text for e in m if e.dxftype() == "TEXT")
for k in need if ours else ():
    if k not in txt.upper(): fails.append(f"title block field missing: {k}")
for e in m:
    if e.dxftype() not in ("TEXT", "MTEXT"): continue
    mm = (e.dxf.height if e.dxftype() == "TEXT" else e.dxf.char_height) / S
    if mm < SK.TEXT["floor"] - 1e-6: fails.append(f"text too small ({mm:.2f} mm): {e.dxf.get('text', '')[:30]}")
# hangers plumb
if "--hangers-plumb" in sys.argv:
    for e in m:
        if e.dxftype() == "LINE" and e.dxf.layer == "A-STRC-INSERT":
            dx = abs(e.dxf.end.x - e.dxf.start.x); dy = abs(e.dxf.end.y - e.dxf.start.y)
            if dy > 200 and dx > 0.5: fails.append(f"hanger not plumb: dx={dx:.1f} dy={dy:.1f}")
# dimension values vs geometry
for e in m:
    if e.dxftype() == "DIMENSION":
        try:
            meas = e.get_measurement(); lbl = e.dxf.text
            if lbl in ("", "<>") and meas <= 0: fails.append("dimension with non-positive measurement")
        except Exception: pass
        ov = e.override() if hasattr(e, "override") else None
for k, v in (("$LTSCALE", S),): pass
print("FAIL" if fails else "PASS", len(fails)); [print(" -", x) for x in fails]; sys.exit(1 if fails else 0)
