"""Reference build: J1 ridge detail in the ISO house style.
Run: python3 example_section.py [notes|tags] [outdir] --spec spec.json [--accent]
Copy-and-edit for a new detail: change PARAMS + geometry block + NOTES. Everything else is the kit."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="example_section.py [notes|tags] [outdir] --spec spec.json [--accent]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import json, math, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dxfkit import *
import annotate as ANN
import hatches as HH

def _peek_spec(argv):
    if "--spec" in argv:
        i = argv.index("--spec")
        if i + 1 < len(argv) and os.path.isfile(argv[i + 1]):
            try: return json.loads(open(argv[i + 1], encoding="utf-8").read())
            except ValueError: pass
    return {}

SPEC = _peek_spec(sys.argv)
FRAME = SK.from_argv(sys.argv)                          # exit 2 + question when sheet.frame is unanswered
MODE = sys.argv[1] if len(sys.argv) > 1 else "notes"
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
SHEET_CFG = SPEC.get("sheet") or {}
SIZE = SHEET_CFG.get("size", "A2")
ORIENT = SHEET_CFG.get("orientation", "landscape")
SC = int(SHEET_CFG.get("scale", 10))
LANG = SPEC.get("lang", "ID")
STATUS = SPEC.get("status", "DRAFT")
PROJECT = SPEC.get("project", "EXAMPLE STUDIO - Example Building")

# ---- PARAMS (mm). Each GUESS must be flagged on the sheet notes ----
H, t = 3000, 600; VO = t / math.cos(math.radians(60)); HI = H - VO
YCUT, COVER, DB, DL, R_ARRIS, PLENUM, LIN, SLOT, HANG_X = 350, 50, 22, 16, 50, 900, 25, 160, 220
doc = new_doc(SIZE, SC); msp = doc.modelspace(); sh = Sheet(SIZE, SC, FRAME, orientation=ORIENT); S = SC
OX, OY = 2360, 800; W = lambda x, y: (OX + x, OY + y)
frame(msp, sh)
yo = lambda x: H - T60 * abs(x); yi = lambda x: HI - T60 * abs(x); yl = lambda x: HI - PLENUM - T60 * abs(x)

# ---- concrete (closed polyline with arcs) + vector hatch + ISO break lines ----
xo, xi = (H - YCUT) / T60, (HI - YCUT) / T60
ol, orr, _ = wedge_fillet((0, H), R_ARRIS); il, ir, _ = wedge_fillet((0, HI), R_ARRIS); bg = bulge_for(120)
conc = [(W(-xo, YCUT), 0), (W(*ol), -bg), (W(*orr), 0), (W(xo, YCUT), 0), (W(xi, YCUT), 0), (W(*ir), bg), (W(*il), 0), (W(-xi, YCUT), 0)]
msp.add_lwpolyline([(p[0], p[1], 0, 0, b) for p, b in conc], format="xyseb", close=True, dxfattribs={"layer": "A-STRC-CONC"})
HH.fill(msp, "concrete", HH.flatten([(p[0], p[1], b) for p, b in conc]), S)
for x_left, x_right in ((-xo, -xi), (xi, xo)):
    cx = (x_left + x_right) / 2; ext = 3.0 * S; amp = 1.6 * S; zw = (x_right - x_left) * 0.12
    brk_pts = [W(x_left - ext, YCUT), W(cx - 2 * zw, YCUT), W(cx - zw, YCUT + amp), W(cx + zw, YCUT - amp), W(cx + 2 * zw, YCUT), W(x_right + ext, YCUT)]
    msp.add_lwpolyline(brk_pts, dxfattribs={"layer": "A-ANNO-BREAK"})

# ---- exterior impregnation line ----
Hw = H + 12 / math.cos(math.radians(60)); wl, wr, _ = wedge_fillet((0, Hw), R_ARRIS + 12); xw = (Hw - YCUT) / T60
msp.add_lwpolyline([(*W(-xw, YCUT), 0, 0, 0), (*W(*wl), 0, 0, -bg), (*W(*wr), 0, 0, 0), (*W(xw, YCUT), 0, 0, 0)], format="xyseb", dxfattribs={"layer": "X-ACC-WATER" if "--accent" in sys.argv else "A-FINI-WPROOF"})

# ---- rebar: bent transverse bars (true width) ----
RB = 110
def bar(Hb):
    l, r, _ = wedge_fillet((0, Hb), RB); xe = (Hb - (YCUT + 30)) / T60
    msp.add_lwpolyline([(*W(-xe, YCUT + 30), 0, 0, 0), (*W(*l), 0, 0, -bg), (*W(*r), 0, 0, 0), (*W(xe, YCUT + 30), 0, 0, 0)], format="xyseb", dxfattribs={"layer": "A-STRC-REBAR", "const_width": DB})
    return Hb
off = (COVER + DB / 2) / math.cos(math.radians(60)); Hb_out, Hb_in = bar(H - off), bar(HI + off)
def dots(Hl, sgn, crown):
    pts = [(0, crown)] + [(s * k, Hl + sgn * 48 - T60 * k) for k in range(150, 1400, 100) for s in (-1, 1) if Hl + sgn * 48 - T60 * k > YCUT + 60]
    for x, y in pts:
        msp.add_circle(W(x, y), DL / 2, dxfattribs={"layer": "A-STRC-REBAR"})
        hh = msp.add_hatch(color=7, dxfattribs={"layer": "A-STRC-REBAR"}); hh.paths.add_edge_path().add_arc(W(x, y), DL / 2, 0, 360)
dots(Hb_out, -1, Hb_out - 2 * RB + (RB - 24)); dots(Hb_in, +1, Hb_in - RB + 30)
for xk in (500, 900, 1250):
    for s in (-1, 1):
        a = (s * xk, Hb_out - T60 * xk); b = (a[0] - s * 414, a[1] - 239)
        msp.add_line(W(*a), W(*b), dxfattribs={"layer": "A-STRC-TIE"})

# ---- plenum services, lining, inserts, PLUMB hangers ----
dc = (0, HI - PLENUM / 2)
for r in (175, 155): msp.add_circle(W(*dc), r, dxfattribs={"layer": "A-MEP-DUCT"})
for s in (-1, 1): msp.add_circle(W(s * 330, 900), 30, dxfattribs={"layer": "A-MEP-DUCT"})
x0 = SLOT / 2; xt = (HI - PLENUM - YCUT) / T60; xb = (HI - PLENUM - 2 * LIN - YCUT) / T60
for s in (-1, 1):
    poly = [W(s * x0, yl(x0)), W(s * xt, YCUT), W(s * xb, YCUT), W(s * x0, yl(x0) - 2 * LIN)]
    msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "A-FINI-LINING"}); HH.parallel(poly, S, 3.6, 45, "A-HATCH", msp)
for s in (-1, 1):
    X = s * HANG_X; Yp = yi(X); u = (0.5 * s, -0.866); n = (0.866 * s, 0.5)
    c = [(X - 50 * u[0], Yp - 50 * u[1]), (X + 50 * u[0], Yp + 50 * u[1])]
    msp.add_lwpolyline([W(*p) for p in [c[0], c[1], (c[1][0] + 25 * n[0], c[1][1] + 25 * n[1]), (c[0][0] + 25 * n[0], c[0][1] + 25 * n[1])]], close=True, dxfattribs={"layer": "A-STRC-INSERT"})
    ytop, ybot = Yp, yl(X)
    for dx in (-6, 6): msp.add_line(W(X + dx, ytop), W(X + dx, ybot), dxfattribs={"layer": "A-STRC-INSERT"})
    msp.add_lwpolyline([W(X - 22, ytop - 14), W(X + 22, ytop - 14), W(X + 22, ytop - 4), W(X - 22, ytop - 4)], close=True, dxfattribs={"layer": "A-STRC-INSERT"})
    msp.add_lwpolyline([W(X - 30, ybot), W(X + 30, ybot), W(X + 30, ybot - 14), W(X - 30, ybot - 14)], close=True, dxfattribs={"layer": "A-STRC-INSERT"})

# ---- dimensions (oblique ticks) + level marker + grid-free axis ----
dim_aligned(msp, sh, W(1300 - 519.6, yo(1300) - 300), W(1300, yo(1300)), -450)
dim_linear(msp, sh, W(-560, 1000), W(-300, yi(300)), W(-300, yl(300)), 90)
dim_linear(msp, sh, W(0, 590), W(-SLOT / 2, yl(SLOT / 2) - 2 * LIN), W(SLOT / 2, yl(SLOT / 2) - 2 * LIN), 0)
level_marker(msp, sh, W(1850, H), "+3000 (LOKAL)", side=1, length=800)
msp.add_line(W(0, -200), W(0, H + 250), dxfattribs={"layer": "A-GRID"})

# ---- layout elements placed BEFORE Annotator so Annotator sees all obstacles ----
COL_X = 4620
if MODE != "tags":
    notes_block(msp, sh, COL_X, 3750, "CATATAN UMUM", ["Potongan tegak lurus punggung; bidang lipatan 60 derajat (INFERRED, model Rhino).",
        "Satuan mm. Datum lokal: puncak luar tajam = +3000.", "Muka luar beton ekspos, tanpa kulit logam. Waterproofing luar belum diputuskan.",
        "Seluruh dimensi TEBAKAN kecuali INFERRED. Verifikasi oleh insinyur struktur."], n=34)
text(msp, "ARSIRAN", (COL_X, 1650), h=TXT["h"] * S, bold=True); hatch_legend(msp, sh, COL_X, 1450, S, keys=["concrete", "board"])
detail_title(msp, sh, (250, 3600), "J1", "Detail puncak lipatan atap", f"1:{SC}", "A-501")
scale_bar(msp, sh, 250, 500, 100, n=5)
title_block(msp, sh, dict(owner=PROJECT, doctype="DETAIL", title="J1 PUNCAK LIPATAN ATAP", subtitle="Potongan tegak lurus punggung",
    dwgno="J1-R0", scale=f"1:{SC} ({SIZE})", status=STATUS, rev="R0", date="10.11.26", sheet="1/3", by="3BODY"))

# ---- annotation: both modes from ONE list (text, label hint, target) ----
NOTES = [
    ("IMPREGNASI SILANE (OPSI 1)", (1150, 2650), (560, yo(560) + 14)),
    ("ARRIS BULAT R50 (TEBAKAN)", (450, 3150), (25, 2943)),
    ("BETON STRUKTUR t=600 (TEBAKAN)", (1250, 1950), (1010, 1015)),
    ("TULANGAN LUAR D22, SELIMUT 50", (1250, 2400), (700, Hb_out - T60 * 700)),
    ("TULANGAN DALAM D22 MENERUS", (1250, 1250), (640, Hb_in - T60 * 640)),
    ("CHANNEL + HANGER M12 TEGAK", (-900, 2000), (-HANG_X - 25, yi(HANG_X) - 10)),
    ("LINING 25, PANEL MODUL", (-420, 120), (-200, yl(200) - LIN)),
    ("SLOT PUNGGUNG 160", (330, 130), (SLOT / 2 + 12, yl(SLOT / 2) - 20)),
    ("DUCT AC D350 + INSULASI", (-900, 1500), (-60, dc[1] + 160)),
]
if MODE == "tags":
    for i, (_, lp, tp) in enumerate(NOTES, 1):
        tag(msp, sh, i, W(*lp)); tag_leader(msp, sh, W(*lp), W(*tp))
    key_notes(msp, sh, COL_X, 3750, "LEGENDA", [n[0] for n in NOTES])
else:
    fb = ((OX - xo) / S - 2, (OY + YCUT) / S - 4, (OX + xo) / S + 2, (OY + H) / S + 4)
    reg = (sh.x0 / S, sh.y0 / S, sh.x1 / S, sh.y1 / S)
    ann = ANN.Annotator(sh, fb, reg, col_gap=5.0)
    ann.collect_obstacles(msp); ann.collect_lines(msp)
    for txt, _lp, tp in NOTES:
        wtp = W(*tp)
        ann.add((wtp[0] / S, wtp[1] / S), [txt], side=1 if tp[0] >= 0 else -1)
    bad = ann.place(); ann.draw(msp)
    if bad: print("WARN unplaced notes:", [n.lines for n in bad], file=sys.stderr)

stack_order(doc)
base = os.path.join(OUT, f"J1_{MODE}")
doc.saveas(base + ".dxf"); render(doc, sh.w, sh.h, base + ".png", dpi=80); print("ok", base)
