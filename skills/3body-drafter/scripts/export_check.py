"""export_check.py set.pdf [file.svg] - proves the deliverable is editable and print-true. Exit 1 on failure.
PDF: page size = ISO A-series (+-1.5 mm); real fonts + extractable text (not curves); OCG layers incl. SHEET/TITLE/DRAWING/HATCH/ANNOTATION; stroke widths are ISO 128-23 values (mm) with >=3 distinct widths and max >= 0.5 mm.
SVG: <text> present; top-level groups per category."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="export_check.py set.pdf [file.svg]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import sys, re, pypdf
ISO_W = {0.13, 0.18, 0.25, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0}
A = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}
def check_pdf(p):
    f = []; r = pypdf.PdfReader(p)
    sizes = {(round(float(pg.mediabox.width) / 72 * 25.4), round(float(pg.mediabox.height) / 72 * 25.4)) for pg in r.pages}
    if len(sizes) > 1: f.append(f"set has {len(sizes)} different paper sizes {sorted(sizes)}: every sheet of a set must be the SAME size")
    for i, pg in enumerate(r.pages, 1):
        w, h = float(pg.mediabox.width) / 72 * 25.4, float(pg.mediabox.height) / 72 * 25.4
        if not any(abs(w - a) < 1.5 and abs(h - b) < 1.5 for a, b in A.values()): f.append(f"p{i}: page {w:.0f}x{h:.0f} mm is not an ISO A sheet (printed scale wrong)")
        fonts = pg["/Resources"].get("/Font", {}) if "/Resources" in pg else {}
        if not fonts or len((pg.extract_text() or "").strip()) < 20: f.append(f"p{i}: no real text (curves) - not editable")
        for k, fo in fonts.items():
            fd = fo.get_object().get("/FontDescriptor")
            if fd is None or not any(x in fd.get_object() for x in ("/FontFile", "/FontFile2", "/FontFile3")): f.append(f"p{i}: font {k} NOT embedded (viewers substitute it and may draw text as a stroked block)")
        c = pg.get_contents().get_data().decode("latin1"); ws = {round(float(x) / 72 * 25.4, 2) for x in re.findall(r"([\d.]+) w\s", c) if float(x) > 0}
        if re.search(r"\bBT\b", c) and not re.search(r"0 Tr", c): f.append(f"p{i}: text without explicit fill render mode 0 (stroke state may leak into text)")
        bad = [x for x in ws if min(abs(x - k) for k in ISO_W) > 0.02]
        if bad: f.append(f"p{i}: stroke widths not ISO series: {sorted(bad)}")
        if len(ws) < 3 or max(ws, default=0) < 0.5: f.append(f"p{i}: weak lineweight hierarchy {sorted(ws)}")
    rank = {"SHEET": 0, "TITLE": 1, "HATCH": 2, "DRAWING": 3, "SYMBOL": 4, "DIMENSION": 5, "ANNOTATION": 6}
    oc0 = r.trailer["/Root"].get("/OCProperties"); nm = {}
    if oc0:
        for o in oc0["/OCGs"]: ob = o.get_object(); nm[ob["/Name"]] = ob["/Name"].split(" |")[0]
    for i, pg in enumerate(r.pages, 1):
        props = {k: v.get_object()["/Name"] for k, v in pg["/Resources"].get("/Properties", {}).items()}
        seq = [rank[nm[props[m]]] for m in re.findall(r"/OC /(\w+) BDC", pg.get_contents().get_data().decode("latin1")) if m in props and props[m] in nm]
        if seq != sorted(seq): f.append(f"p{i}: stacking order wrong (must be sheet, kop, hatch, drawing, symbol, dimension, text on top)")
    oc = r.trailer["/Root"].get("/OCProperties")
    names = [o.get_object()["/Name"] for o in oc["/OCGs"]] if oc else []
    for cat in ("SHEET", "TITLE", "DRAWING", "ANNOTATION"):
        if not any(n.startswith(cat + " |") for n in names): f.append(f"no layer group {cat}")
    return f
def check_svg(p):
    s = open(p, encoding="utf-8").read(); f = []
    if "<text" not in s: f.append("svg: no <text>")
    if len(re.findall(r'<g id="(SHEET|TITLE|DRAWING|HATCH|ANNOTATION|DIMENSION|SYMBOL)"', s)) < 4: f.append("svg: fewer than 4 category groups")
    return f
if __name__ == "__main__":
    f = check_pdf(sys.argv[1]) + (check_svg(sys.argv[2]) if len(sys.argv) > 2 else [])
    print("PASS" if not f else "FAIL"); [print(" ", x) for x in f]; sys.exit(1 if f else 0)
