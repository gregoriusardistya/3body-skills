"""Shared limasan frame model (single source of truth) + S-01 roof-frame plan (A1) + S-04 isometric (A1). One paper size for the whole set (A1).
All member sizes are GUESS; layout follows the Meru Sanur type (limasan, ironwood, exposed joinery)."""
import math, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np
from dxfkit import *
import lineweights as LW
import annotate as A
PAPER = "A1"
CLS_LAYER = dict(outline="A-STRC-EDGE", sil="A-STRC-SIL", crease="A-STRC-CREASE", grain="A-STRC-GRAIN", dashed="A-HIDD-JOINT")
import solid3d as S3
from solid3d import Solid, box_between, View
FRAME = SK.from_argv(sys.argv)   # --spec spec.json
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = ARGS[0] if ARGS else "."
WANT_OBJ = "--obj" in sys.argv        # 3D model only when the user asked
T30 = math.tan(math.radians(30)); C30 = math.cos(math.radians(30))
X = [0, 3000, 6000, 9000]; Y = [0, 3000, 6000]; OH = 1200
ZR = 3200; ZB = 3500; ZT = 3800         # column top / ring beam top / tie beam top

def zb(d): return ZB + T30 * d           # rafter bottom plane at distance d inward from the wall line
def model():
    P = []
    ax = lambda *a: np.array(a, float)
    for x in X:
        for y in Y:
            if (x in (3000, 6000) and y == 3000): continue
            P.append(box_between(f"COL {x},{y}", "col", (x, y, 0), (x, y, ZR), 250, 250, up=(1, 0, 0), grain=True))
    for y in (0, 6000): P.append(box_between(f"RB y{y}", "ring", (0, y, ZR + 150), (9000, y, ZR + 150), 150, 300, up=(0, 0, 1)))
    for x in (0, 9000): P.append(box_between(f"RB x{x}", "ring", (x, 0, ZR + 150), (x, 6000, ZR + 150), 150, 300, up=(0, 0, 1)))
    for x in (3000, 6000): P.append(box_between(f"TIE x{x}", "tie", (x, -100, ZB + 150 + 150), (x, 6100, ZB + 150 + 150), 150, 300, up=(0, 0, 1)))
    zr = ZB + 300 + T30 * 3000 * 0 + 1200 - 1200
    ridge_z = ZB + T30 * 3000 + 75 / C30 + 0
    for x in (3000, 6000): P.append(box_between(f"RP {x}", "post", (x, 3000, ZT), (x, 3000, ridge_z - 125), 150, 150, up=(1, 0, 0)))
    P.append(box_between("RIDGE", "ridge", (3000 - 100, 3000, ridge_z), (6000 + 100, 3000, ridge_z), 120, 250, up=(0, 0, 1)))
    def cen(p0, p1, W, D):          # centreline of a sloped member whose bottom face lies on the roof bottom plane
        p0, p1 = np.array(p0, float), np.array(p1, float); a = S3.unit(p1 - p0); s = S3.unit(np.cross((0, 0, 1), a)); u = np.cross(a, s)
        return p0 + u * D / 2, p1 + u * D / 2
    def rafter(name, p0, p1, W=60, D=150, kind="raf"):
        c0, c1 = cen(p0, p1, W, D); P.append(box_between(name, kind, c0, c1, W, D, up=(0, 0, 1)))
    # common rafters: S and N slopes (run along y), clipped short of hips
    for x in range(600, 9000, 600):
        run = min(x, 9000 - x, 3000) - 90
        for side in (0, 1):
            if side == 0: d0, d1 = -OH, (3000 if 3000 <= x <= 6000 else run)
            else: d0, d1 = -OH, (3000 if 3000 <= x <= 6000 else run)
            y0, y1 = (-OH, d1) if side == 0 else (6000 + OH, 6000 - d1)
            rafter(f"RAF S{x}" if side == 0 else f"RAF N{x}", (x, y0, zb(d0)), (x, y1, zb(d1)))
    for y in range(600, 6000, 600):
        run = min(y, 6000 - y) - 90
        for side in (0, 1):
            x0, x1 = (-OH, run) if side == 0 else (9000 + OH, 9000 - run)
            rafter(f"RAF W{y}" if side == 0 else f"RAF E{y}", (x0, y, zb(-OH)), (x1, y, zb(run)))
    # hips
    for (cx, cy, rx, ry) in ((0, 0, 3000, 3000), (9000, 0, 6000, 3000), (0, 6000, 3000, 3000), (9000, 6000, 6000, 3000)):
        dx, dy = (rx - cx), (ry - cy); u = np.array((dx, dy)) / math.hypot(dx, dy); e = (cx - u[0] * OH, cy - u[1] * OH)
        d_e = -OH / math.sqrt(2) * math.sqrt(2) * 1.0       # eave corner overhang measured to nearest wall = -OH
        rafter(f"HIP {cx},{cy}", (e[0], e[1], zb(-OH)), (rx, ry, zb(3000)), W=100, D=250, kind="hip")
    return P

def draw_classed(msp, pieces, off, SC, kind):
    """Each piece gets (layer by class) + (entity lineweight by hierarchy: class -> depth tier -> member-size cap). This is what gives shadow/gradation instead of one heavy weight."""
    pol = LW.policy(PAPER, kind)
    for pc in pieces:
        cls = pc["cls"]; key = {"outline": "outline", "sil": "sil", "crease": "crease", "grain": "surface", "dashed": "hidden"}[cls]
        w = LW.width_for(key, pol, pc["t"], pc["member_w"] / SC) if key in ("outline", "sil", "crease") else pol[key]
        msp.add_lwpolyline([(off[0] + p[0], off[1] + p[1]) for p in pc["pts"]], dxfattribs={"layer": CLS_LAYER[cls], **lw(w)})

def fit_scale(w_mm, h_mm, space_w, space_h, series=(10, 20, 50, 100, 200)):
    """largest ISO 5455 scale (smallest denominator) whose drawing fits the space (paper mm)."""
    for d in series:
        if w_mm / d <= space_w and h_mm / d <= space_h: return d
    return series[-1]

def frame_kit(msp_doc_kind, SC, kind):
    doc = new_doc(PAPER, SC, kind=kind); sh = Sheet(PAPER, SC, FRAME); frame(doc.modelspace(), sh); return doc, doc.modelspace(), sh

def sheet_plan():
    """S-01 DENAH RANGKA ATAP. Drawing space left, text space right (ISO 9431). Scale chosen by fit_scale."""
    P = model()
    for sd in P:
        if sd.kind in ("col", "ring", "tie", "post"): sd.style = "dashed"
    SC = 50; doc, msp, sh = frame_kit(None, SC, "plan")
    ox, oy = sh.x0 + 150 * SC + 1200, sh.y0 + 150 * SC + 1200          # origin of grid A/1 in model mm (paper 118/100 from the drawing-space corner)
    v = View("plan")
    draw_classed(msp, S3.render_classed(P, v, emit=lambda sd: sd.kind != "raf"), (ox, oy), SC, "plan")
    draw_classed(msp, S3.render_classed(P, v, emit=lambda sd: sd.kind == "raf"), (ox, oy), SC, "plan")
    # grid + bubbles (end of the grid line, circle d=9 mm)
    for i, x in enumerate(X):
        msp.add_line((ox + x, oy - 1700), (ox + x, oy + 6000 + 1700), dxfattribs={"layer": "A-GRID"}); A.grid_bubble(msp, sh, (ox + x, oy + 6000 + 1700), "ABCD"[i], (0, 1))
    for j, y in enumerate(Y):
        msp.add_line((ox - 1700, oy + y), (ox + 9000 + 1700, oy + y), dxfattribs={"layer": "A-GRID"}); A.grid_bubble(msp, sh, (ox - 1700, oy + y), str(j + 1), (-1, 0))
    for a, b in zip(X[:-1], X[1:]): dim_linear(msp, sh, (ox + a, oy - 2150), (ox + a, oy - 1200), (ox + b, oy - 1200), 0)
    dim_linear(msp, sh, (ox, oy - 2700), (ox, oy - 1200), (ox + 9000, oy - 1200), 0)
    for a, b in zip(Y[:-1], Y[1:]): dim_linear(msp, sh, (ox - 3000, oy + a), (ox - 2400, oy + a), (ox - 2400, oy + b), 90)
    dim_linear(msp, sh, (ox - 3700, oy), (ox - 2400, oy), (ox - 2400, oy + 6000), 90)
    # text space (right column) : title, north arrow, legend, notes
    tx = sh.x0 + 650 * SC
    text(msp, "DENAH RANGKA ATAP LIMASAN", (sh.x0 + 8 * SC, sh.y1 - 14 * SC), h=7 * SC, bold=True)
    text(msp, "SKALA 1:50", (sh.x0 + 8 * SC, sh.y1 - 24 * SC), h=3.5 * SC)
    A.north = None; north_arrow(msp, sh, (tx + 85 * SC, sh.y1 - 25 * SC), r=8 * SC)
    text(msp, "KETERANGAN", (tx, sh.y1 - 14 * SC), h=3.5 * SC, bold=True)
    for k, (cls, lab) in enumerate((("outline", "SILUET RANGKA"), ("sil", "BATAS ANTAR ELEMEN"), ("crease", "SUDUT PERMUKAAN ELEMEN"), ("dashed", "ELEMEN DI BAWAH (GARIS PUTUS)"))):
        yy = sh.y1 - (26 + 8 * k) * SC; pol = LW.policy(PAPER, "plan")
        w = pol["outline" if cls == "outline" else "sil" if cls == "sil" else "crease" if cls == "crease" else "hidden"]
        msp.add_line((tx, yy), (tx + 16 * SC, yy), dxfattribs={"layer": CLS_LAYER[cls], **lw(w)}); text(msp, lab, (tx + 20 * SC, yy - 1.0 * SC), h=2.5 * SC)
    notes_block(msp, sh, tx, sh.y1 - 70 * SC, "CATATAN", [
        "Sumbu A-D = 3 x 3000 mm, 1-3 = 2 x 3000 mm. Tritisan 1200 mm. Kemiringan atap 30 derajat (TEBAKAN).",
        "SEMUA DIMENSI ELEMEN = TEBAKAN (GUESS): usuk 60 x 150 @ 600, jurai 100 x 250, bubungan 120 x 250. Bukan gambar produksi.",
        "Detail D1 pada S-02, D2 pada S-03, D3 pada S-04. Isometri pada S-05."], n=40)
    # callouts: leader-routed by the Annotator
    fb = ((ox - 3700) / SC, (oy - 2700) / SC, (ox + 9000 + 2150) / SC, (oy + 6000 + 1700 + 9 * SC / SC) / SC * 1.0)
    fb = ((ox - 3700) / SC, (oy - 2700) / SC, (ox + 11150) / SC, (oy + 6000 + 1700) / SC + 9)
    an = A.Annotator(sh, fb, (sh.x0 / SC + 1, sh.y0 / SC + 14, tx / SC - 4, sh.y1 / SC - 30), col_gap=6.0); an.collect_obstacles(msp); an.collect_lines(msp)
    for lab, (px, py), txt in (("D1", (0, 3000), "SAMBUNGAN KOLOM - BALOK KELILING"), ("D2", (4500, 3000), "PERTEMUAN USUK - BUBUNGAN"), ("D3", (4500, 6000), "TEPI ATAP (EAVE)")):
        an.add(((ox + px) / SC, (oy + py) / SC), [f"{lab} - {txt} (SHEET " + dict(D1="S-02", D2="S-03", D3="S-04")[lab] + ")"], "dot")
    bad = an.place(); an.draw(msp)
    scale_bar(msp, sh, sh.x0 + 10 * SC, sh.y0 + 12 * SC, 1000, n=4)
    title_block(msp, sh, dict(owner="SPA 5 UNPAR (ref. Meru Sanur)", doctype="DENAH", title="DENAH RANGKA ATAP", subtitle="Atap limasan kayu, grid A-D / 1-3",
                              dwgno="S-01", scale="1:50", status="DRAFT", rev="R0", date="10.11.26", sheet="1/5", by="GA"))
    stack_order(doc); doc.saveas(os.path.join(OUT, "S-01_denah_rangka_atap.dxf")); return len(P), [n.lines for n in bad]

def sheet_iso():
    P = model(); v = View("iso"); res = S3.render_classed(P, v)
    allp = np.array([p for pc in res for p in pc["pts"]]); mn, mx = allp.min(0), allp.max(0)
    SC = fit_scale(mx[0] - mn[0], mx[1] - mn[1], 600, 400); doc, msp, sh = frame_kit(None, SC, "iso")
    W_, H_ = mx[0] - mn[0], mx[1] - mn[1]; off = (sh.x0 + (20 + (630 - W_ / SC) / 2) * SC - mn[0], sh.y0 + (70 + (440 - H_ / SC) / 2) * SC - mn[1])
    draw_classed(msp, res, off, SC, "iso")
    text(msp, "ISOMETRI RANGKA ATAP LIMASAN (TERPASANG)", (sh.x0 + 8 * SC, sh.y1 - 14 * SC), h=7 * SC, bold=True)
    text(msp, f"SKALA 1:{SC} PADA SUMBU (ISOMETRI, TANPA PENGECILAN SUMBU)", (sh.x0 + 8 * SC, sh.y1 - 24 * SC), h=3.5 * SC)
    tx = sh.x0 + 650 * SC
    text(msp, "KETERANGAN", (tx, sh.y1 - 14 * SC), h=3.5 * SC, bold=True)
    pol = LW.policy(PAPER, "iso")
    for k, (cls, key, lab) in enumerate((("outline", "outline", "SILUET RANGKA (DEKAT = TEBAL)"), ("sil", "sil", "BATAS ANTAR ELEMEN"), ("crease", "crease", "SUDUT PERMUKAAN"), ("grain", "surface", "SERAT KAYU"))):
        yy = sh.y1 - (26 + 8 * k) * SC; msp.add_line((tx, yy), (tx + 16 * SC, yy), dxfattribs={"layer": CLS_LAYER[cls], **lw(pol[key])}); text(msp, lab, (tx + 20 * SC, yy - 1.0 * SC), h=2.5 * SC)
    notes_block(msp, sh, tx, sh.y1 - 70 * SC, "CATATAN", ["Garis makin tipis ke arah belakang (hirarki ketebalan garis = kedalaman).", "Ukuran elemen = TEBAKAN, sama dengan S-01.", "Tanpa penutup atap, untuk memperlihatkan sambungan dan susunan rangka."], n=40)
    if WANT_OBJ: S3.export_obj(P, os.path.join(OUT, "meru_frame.obj"))
    title_block(msp, sh, dict(owner="SPA 5 UNPAR (ref. Meru Sanur)", title="ISOMETRI RANGKA ATAP", subtitle="tanpa penutup", doctype="ISOMETRI",
                              dwgno="S-05", scale=f"1:{SC} (iso)", status="DRAFT", rev="R0", date="10.11.26", sheet="5/5", by="GA"))
    stack_order(doc); doc.saveas(os.path.join(OUT, "S-05_isometri.dxf")); return len(P), SC

if __name__ == "__main__":
    print(sheet_plan(), sheet_iso())
