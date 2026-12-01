"""Sheets S-02 (D1 column-ring beam, section + plan) and S-03 (D2 ridge, D3 eave) of a limasan roof frame (ironwood), after The Meru Sanur. A1, 1:10, one paper size for the set.
STATUS: all member sizes are GUESS (project publishes none). Source facts: Yolodi+Maria Architects; limasan roofs, ironwood & merbau, exposed joinery."""
import math, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from dxfkit import *
from detailkit import *
import hatches as H
FRAME = SK.from_argv(sys.argv)   # --spec spec.json
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
PART = sys.argv[2] if len(sys.argv) > 2 else "S02"
SC = 5
doc = new_doc("A1", SC, kind="detail"); msp = doc.modelspace(); sh = Sheet("A1", SC, FRAME); S = SC
frame(msp, sh)
import annotate as AN
T30 = math.tan(math.radians(30)); C30 = math.cos(math.radians(30))
TB = "A-STRC-TIMB"; ST = "A-STRC-SIL"; RF = "A-STRC-SIL"; MB = "A-FINI-MEMB"; HJ = "A-HIDD-JOINT"; VB = "A-VIEW-BEYOND"

def roof_layers(d, p0, p1, x_from=None):
    """roof build-up on a rafter top line p0->p1 (real mm, p0 lower-left). Returns nothing; draws deck 20, membrane, counter-batten 30, battens 30x40 @250 (cut), sirap 12."""
    ang = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0])); L = math.dist(p0, p1)
    def strip(off0, t, a=0.0, b=None):
        b = L if b is None else b; a_ = math.radians(ang); ux, uy = math.cos(a_), math.sin(a_); nx, ny = -uy, ux
        q = lambda s, o: (p0[0] + ux * s + nx * o, p0[1] + uy * s + ny * o)
        return [q(a, off0), q(b, off0), q(b, off0 + t), q(a, off0 + t)]
    deck = strip(0, 20); d.poly(deck, RF); d.hatch_long(deck, ang)                # papan alur 20 (open underlayment visible from below)
    mem = strip(20, 2); d.poly(mem, MB); d.solid(mem)                              # membrane = heavy solid line
    cb = strip(22, 30); d.poly(cb, RF); d.hatch_long(cb, ang)                      # counter-batten along slope
    a_ = math.radians(ang); ux, uy = math.cos(a_), math.sin(a_); nx, ny = -uy, ux
    s = 140
    while s < L - 120:                                                              # battens across slope, cut across grain
        o = 52; q = lambda ss, oo: (p0[0] + ux * ss + nx * oo, p0[1] + uy * ss + ny * oo)
        sq = [q(s, o), q(s + 30, o), q(s + 30, o + 40), q(s, o + 40)]; d.poly(sq, RF)
        d.line(sq[0], sq[2], 'A-STRC-GRAIN'); d.line(sq[1], sq[3], 'A-STRC-GRAIN'); s += 250
    sh_ = strip(92, 14, 40, L - 10); d.poly(sh_, RF); d.hatch_long(sh_, ang)       # sirap ulin 12-14
    return strip

unplaced = []
BW, BD = 150, 300; CW = 250
if PART == 'S02':
    # ===================== D1  column-ring beam joint (section along beam) =====================
    d1 = Detail(msp, sh, (330 * SC, 430 * SC), SC)
    BW, BD = 150, 300; CW = 250
    beam = [(-650, 0), (650, 0), (650, BD), (-650, BD)]
    mort = [(-77, 0), (77, 0), (77, 122), (-77, 122)]
    d1.line((-650, BD), (650, BD), TB); d1.line((-650, 0), (650, 0), TB)
    d1.member_break(0, BD, 0, -650, axis="h"); d1.member_break(0, BD, 0, 650, axis="h")
    col = [(-CW / 2, -560), (CW / 2, -560), (CW / 2, 0), (75, 0), (75, 120), (-75, 120), (-75, 0), (-CW / 2, 0)]
    d1.poly([(-CW / 2, 0), (-75, 0), (-75, 120), (75, 120), (75, 0), (CW / 2, 0)], TB, close=False); d1.hatch_long([(-75, 0), (75, 0), (75, 120), (-75, 120)], 90)
    d1.member_break(-CW / 2, CW / 2, 0, -560)
    d1.poly(mort, HJ, close=False)                                             # mortise outline (2 mm clearance) hidden in beam
    d1.circle((0, 62), 10, ST); d1.circle((0, 62), 11.5, VB); d1.hatch_end(-10, 52, 10, 72, rings=False)    # pasak O20 (cut across)
    d1.axis((0, -620), (0, BD + 80))
    d1.dim((-CW / 2, -560), (CW / 2, -560), -40, angle=0)
    d1.dim((660, 0), (660, BD), 40, angle=90)
    d1.note(["PASAK IRONWOOD O20 (DRAWBORE OFFSET 3)"], (0, 62), (-420, 420), side=-1)
    d1.note(["BALOK KELILING 150 x 300 IRONWOOD", "(SERAT HORIZONTAL)"], (500, 250), (430, 520), side=1)
    d1.note(["PURUS 150 x 70 x 120", "CELAH TOLERANSI 2 MM"], (77, 60), (300, -200), side=1)
    d1.note(["KOLOM 250 x 250 IRONWOOD", "(SERAT VERTIKAL)"], (-125, -300), (-420, -380), side=-1)
    d1.title((-650, 640), "D1", "Sambungan kolom - balok keliling", "S-02")
    text(msp, "POTONGAN 1-1 (SEJAJAR BALOK)", d1.p(-650, 560), h=3.5 * S)

    unplaced = d1.place_notes((-1000, -700, 1000, 700), (22, 290, 640, 580))

    # D1 plan section 2-2 at z=60
    d1p = Detail(msp, sh, (330 * SC, 200 * SC), SC)
    pb = [(-650, -75), (650, -75), (650, 75), (-650, 75)]
    d1p.line((-650, 75), (650, 75), TB); d1p.line((-650, -75), (650, -75), TB)
    d1p.member_break(-75, 75, 0, -650, axis="h"); d1p.member_break(-75, 75, 0, 650, axis="h")
    d1p.poly([(-77, -37), (77, -37), (77, 37), (-77, 37)], HJ)           # mortise
    d1p.hatch_end(-75, -35, 75, 35, rings=False); d1p.rect(-75, -35, 75, 35, TB)       # tenon cut across grain
    d1p.rect(-10, -75, 10, 75, ST); d1p.hatch_long([(-10, -75), (10, -75), (10, 75), (-10, 75)], 90)     # pasak cut lengthwise
    d1p.poly([(-CW / 2, -CW / 2), (CW / 2, -CW / 2), (CW / 2, CW / 2), (-CW / 2, CW / 2)], HJ)           # column below, hidden
    d1p.note(["PURUS TERLIHAT DALAM POTONGAN", "(TEGAK LURUS SERAT)"], (0, 20), (150, 260), side=1)
    d1p.note(["KOLOM DI BAWAH (GARIS PUTUS)"], (125, -125), (330, -260), side=1)
    text(msp, "POTONGAN 2-2 (DENAH, Z = +60 DARI DASAR BALOK)", d1p.p(-650, 330), h=3.5 * S)

    unplaced += d1p.place_notes((-800, -300, 800, 380), (22, 105, 640, 280))

if PART == 'S03':
    # ===================== D2  ridge: usuk - balok bubungan - tiang bubungan =====================
    d2 = Detail(msp, sh, (330 * SC, 330 * SC), SC)
    RW, RD = 120, 250; rz = 250 - 150 / C30                       # rafter underside z at ridge
    rb = [(-RW / 2, 0), (RW / 2, 0), (RW / 2, RD), (-RW / 2, RD)]
    d2.poly(rb, TB); d2.hatch_end(-RW / 2, 0, RW / 2, RD, rings=True)
    post = [(-75, -520), (75, -520), (75, 0), (30, 0), (30, 100), (-30, 100), (-30, 0), (-75, 0)]
    d2.poly([(-75, 0), (-30, 0), (-30, 100), (30, 100), (30, 0), (75, 0)], TB, close=False); d2.hatch_long([(-30, 0), (30, 0), (30, 100), (-30, 100)], 90); d2.member_break(-75, 75, 0, -520); d2.poly([(-32, 0), (-32, 102), (32, 102), (32, 0)], HJ, close=False)
    for sgn in (1, -1):
        x0 = sgn * RW / 2
        a = math.radians(-30 * sgn if sgn > 0 else 180 + 30)      # direction down-slope
        ux, uy = math.cos(a), math.sin(a)
        bot0 = (x0, rz); L = 700
        # rafter polygon: underside line from ridge end, thickness 150 perpendicular (toward up)
        n = (math.sin(math.radians(30)) * sgn, math.cos(math.radians(30)))             # outward normal (up)
        top0 = (x0, rz + 150 / C30)
        pts = [bot0, (bot0[0] + ux * L, bot0[1] + uy * L), (top0[0] + ux * L, top0[1] + uy * L), top0]
        n = (math.sin(math.radians(30)) * sgn, math.cos(math.radians(30)))
        d2.poly(pts, TB); d2.hatch_long(pts, math.degrees(a) % 180)
        top1 = pts[2]
        roof_layers(d2, top0 if sgn > 0 else top1, top1 if sgn > 0 else top0)       # drawn from the lower-left end of the top line
        # structural screws O8 x 140, two per rafter, from top surface toward ridge beam (perpendicular to rafter face)
        for t in (180, 330):
            sx = bot0[0] + ux * t + n[0] * 150; sy = bot0[1] + uy * t + n[1] * 150
            d2.line((sx, sy), (sx - n[0] * 140 - ux * 55, sy - n[1] * 140 - uy * 55), ST)
            d2.line((sx - ux * 12, sy - uy * 12), (sx + ux * 12, sy + uy * 12), ST)        # washer/head
    ap = (0, 366)
    rc_r = slope_rect(ap, 330, 25, -30); rc_l = slope_rect(ap, 330, -25, 210)
    for rc, g in ((rc_r, 150), (rc_l, 30)):
        d2.poly(rc, RF); d2.hatch_long(rc, g)
    d2.note(["PAPAN PENUTUP BUBUNGAN 25 (CELAH VENTILASI 20)"], (0, 392), (150, 620), side=1)
    d2.axis((0, -580), (0, 560))
    d2.dim((RW / 2 + 5, 0), (RW / 2 + 5, RD), 190, angle=90)
    d2.note(["BALOK BUBUNGAN 120 x 250", "(DIPOTONG TEGAK LURUS SERAT)"], (0, 200), (-300, 640), side=-1)
    d2.note(["USUK 60 x 150 @ 450", "SEKRUP O8 x 140 (2 BH/USUK)"], (0.866*330+60+0.5*60, 250-0.5*330+0.866*60-95), (520, -330), side=1)
    d2.note(["TIANG BUBUNGAN 150 x 150 + PURUS 60", "(PASAK O16, LIHAT D1)"], (-60, -300), (-420, -420), side=-1)
    d2.note(["MEMBRAN WRB (GARIS TEBAL)"], (60 + 0.866 * 420 + 0.5 * 21, 250 - 0.5 * 420 + 0.866 * 21), (640, 560), side=1, arrow=True)
    d2.note(["SIRAP ULIN 12 / REN 30 x 40 @ 250", "KONTRA-REN 30 / PAPAN ALUR 20"], (-60 - 0.866 * 300 - 0.5 * 70, 250 - 0.5 * 300 + 0.866 * 70), (-880, 330), side=-1)
    d2.title((-900, 900), "D2", "Pertemuan usuk - balok bubungan - tiang", "S-03")

    unplaced += d2.place_notes((-900, -650, 900, 950), (22, 100, 645, 570))

if PART == 'S04':
    # ===================== D3  eave: ring beam, rafter birdsmouth, fascia =====================
    d3 = Detail(msp, sh, (330 * SC, 360 * SC), SC)
    zu = lambda x: T30 * (x + 75)
    beam3 = [(-75, -BD), (75, -BD), (75, 0), (-75, 0)]
    d3.poly(beam3, TB); d3.hatch_end(-75, -BD, 75, 0, rings=True)
    col3 = [(-CW / 2, -BD - 520), (CW / 2, -BD - 520), (CW / 2, -BD), (35, -BD), (35, -BD + 120), (-35, -BD + 120), (-35, -BD), (-CW / 2, -BD)]
    d3.poly([(-CW / 2, -BD), (-35, -BD), (-35, -BD + 120), (35, -BD + 120), (35, -BD), (CW / 2, -BD)], TB, close=False); d3.hatch_long([(-35, -BD), (35, -BD), (35, -BD + 120), (-35, -BD + 120)], 90); d3.member_break(-CW / 2, CW / 2, -BD, -BD - 520); d3.poly([(-37, -BD), (-37, -BD + 122), (37, -BD + 122), (37, -BD)], HJ, close=False)
    xt, xr = -520, 760
    raft = [(xt, zu(xt)), (-75, 0), (12, 0), (12, zu(12)), (xr, zu(xr)), (xr, zu(xr) + 150 / C30), (xt, zu(xt) + 150 / C30)]
    d3.poly(raft, TB); d3.hatch_long(raft, 30)
    # fascia 25 x 190 at the tail
    fas = [(xt - 25, zu(xt) - 50), (xt, zu(xt) - 50), (xt, zu(xt) + 150 / C30 + 40), (xt - 25, zu(xt) + 150 / C30 + 40)]
    d3.poly(fas, TB); d3.hatch_long(fas, 90)
    roof_layers(d3, (xt, zu(xt) + 150 / C30), (xr, zu(xr) + 150 / C30))
    # strap: galvanised steel 3 x 40 over rafter, screwed into beam outer face (solid = thin section)
    d3.solid([(-78, 0), (-75, 0), (-75, -120), (-78, -120)])
    d3.poly([(-78, 0), (-78, 120)], ST, close=False)
    for yy in (-35, -90):
        d3.line((-90, yy), (-60, yy), ST); d3.line((-90, yy - 6), (-90, yy + 6), ST)       # screw shank + head, 2 per strap
    d3.axis((0, -BD - 580), (0, 280))
    d3.dim((-75, -BD), (-75, 0), -110, angle=90)
    d3.note(["BALOK KELILING 150 x 300", "(POTONG TEGAK LURUS SERAT)"], (40, -200), (330, -180), side=1)
    d3.note(["USUK 60 x 150, BIRDSMOUTH KEDALAMAN 50", "DUDUKAN 87 DARI 150 LEBAR BALOK"], (-20, 20), (-480, 430), side=-1)
    d3.note(["PAPAN LIS (FASCIA) 25 x 190"], (xt - 12, zu(xt) + 60), (-720, 120), side=-1)
    d3.note(["PELAT BAJA GALVANIS 3 x 40, SEKRUP", "KE MUKA LUAR BALOK (ANTI-ANGKAT)"], (-76, -60), (-480, -470), side=-1)
    d3.note(["KOLOM 250 x 250 (SENDI PADA BASE: BELUM DIGAMBAR)"], (-110, -BD - 300), (430, -BD - 340), side=1)
    d3.title((-700, 820), "D3", "Tepi atap (eave): balok, usuk, lis", "S-04")

    unplaced += d3.place_notes((-900, -950, 900, 650), (22, 100, 645, 570))

def keyplan(msp, S, o, hi, label):
    """key plan: roof outline 9000 x 6000 (+ overhang) drawn 34 x 23 mm paper, ridge + hips, marker circle at the detail location hi=(x,y) in plan mm."""
    k = 34 * S / 9000; X = lambda x, y: (o[0] + (x + 1200) * k, o[1] + (y + 1200) * k)
    for pts in ([(-1200, -1200), (10200, -1200), (10200, 7200), (-1200, 7200)], [(0, 0), (9000, 0), (9000, 6000), (0, 6000)]):
        msp.add_lwpolyline([X(*p) for p in pts], close=True, dxfattribs={"layer": "A-ANNO-SYMB" if pts[0][0] == -1200 else "A-VIEW-BEYOND"})
    for a, b in (((3000, 3000), (6000, 3000)), ((0, 0), (3000, 3000)), ((0, 6000), (3000, 3000)), ((9000, 0), (6000, 3000)), ((9000, 6000), (6000, 3000))):
        msp.add_line(X(*a), X(*b), dxfattribs={"layer": "A-VIEW-BEYOND"})
    c = X(*hi); msp.add_circle(c, 2.2 * S, dxfattribs={"layer": "A-ANNO-SYMB"}); text(msp, label, (c[0] + 3 * S, c[1] + 1 * S), h=2.5 * S)
    text(msp, "KEY PLAN", (o[0], o[1] + 35 * S), h=2.5 * S, bold=True)
if PART == 'S02': keyplan(msp, S, (668 * SC, 200 * SC), (9000, 6000), "D1")
if PART == 'S03': keyplan(msp, S, (668 * SC, 200 * SC), (3000, 3000), "D2")
if PART == 'S04': keyplan(msp, S, (668 * SC, 200 * SC), (4500, 6000), "D3")
# ===================== legend, notes, title block =====================
LX = 660 * SC
text(msp, "ARSIRAN", (LX, 575 * SC), h=3.5 * S, bold=True)
items = [("timber_long", "KAYU DIPOTONG SEJAJAR SERAT"), ("timber_end", "KAYU DIPOTONG TEGAK LURUS SERAT (X + CINCIN)"), ("solid", "BAJA TIPIS < 2 MM = HITAM PEJAL"), ("memb", "MEMBRAN = GARIS PEJAL TEBAL"), ("hid", "GARIS PUTUS = KAYU/LUBANG TERTANAM")]
for i, (k, lab) in enumerate(items):
    y = (560 - i * 12) * SC; bx = [(LX, y), (LX + 14 * SC, y), (LX + 14 * SC, y + 7 * SC), (LX, y + 7 * SC)]
    msp.add_lwpolyline(bx, close=True, dxfattribs={"layer": VB})
    if k == "timber_long": H.timber_long(msp, bx, S, 0)
    elif k == "timber_end": H.timber_end(msp, (LX, y, LX + 14 * SC, y + 7 * SC), S)
    elif k == "solid":
        hh = msp.add_hatch(color=7, dxfattribs={"layer": ST}); hh.paths.add_polyline_path([(LX, y + 3 * SC), (LX + 14 * SC, y + 3 * SC), (LX + 14 * SC, y + 4 * SC), (LX, y + 4 * SC)])
    elif k == "memb": msp.add_lwpolyline([(LX, y + 3.5 * SC), (LX + 14 * SC, y + 3.5 * SC)], dxfattribs={"layer": MB})
    else: msp.add_lwpolyline([(LX, y + 3.5 * SC), (LX + 14 * SC, y + 3.5 * SC)], dxfattribs={"layer": HJ})
    text(msp, lab, (LX + 17 * SC, y + 2.5 * SC), h=2.5 * S)
notes_block(msp, sh, LX, 470 * SC, "CATATAN UMUM", [
    "Acuan proyek: The Meru Sanur (Yolodi+Maria Architects): atap limasan, kayu ulin (ironwood) dan merbau, joinery terekspos. Sumber publik tidak memuat dimensi rangka.",
    "SEMUA DIMENSI ELEMEN = TEBAKAN (GUESS) dan belum dihitung (SNI 7973 untuk kayu). Verifikasi insinyur struktur wajib.",
    "Kemiringan atap 30 derajat (TEBAKAN). Satuan mm. Semua kayu keras kering oven, kadar air <= 15% saat pasang.",
    "Pasak drawbore: lubang pada purus digeser 3 mm ke arah bahu agar sambungan menarik rapat.",
    "Material penutup (sirap ulin) TEBAKAN; ijuk/genteng belum diputuskan.",
    "D1 pada S-02, D2 pada S-03, D3 pada S-04; terkait dengan Denah S-01 dan Isometri S-05.",
    "Elemen di belakang bidang potong: usuk dan tiang berulang identik, tidak digambar (N/A). Ukuran sekrup, pasak dan pelat = TEBAKAN."], n=38)
meta = dict(S02=("S-02", "D1 SAMBUNGAN KOLOM - BALOK KELILING", "Potongan dan denah sambungan", "2/5"), S03=("S-03", "D2 PERTEMUAN USUK - BUBUNGAN", "Bubungan dan tiang", "3/5"), S04=("S-04", "D3 TEPI ATAP (EAVE)", "Balok keliling, usuk, lis", "4/5"))[PART]
title_block(msp, sh, dict(owner="SPA 5 UNPAR (ref. Meru Sanur)", doctype="DETAIL", title=meta[1], subtitle=meta[2], dwgno=meta[0], scale="1:5", status="DRAFT", rev="R0", date="10.11.26", sheet=meta[3], by="GA"))
scale_bar(msp, sh, sh.x0 + 10 * S, sh.y0 + 12 * S, 100, n=5)
base = os.path.join(OUT, {"S02": "S-02_detail_kolom_balok", "S03": "S-03_detail_bubungan", "S04": "S-04_detail_eave"}[PART])
stack_order(doc); doc.saveas(base + ".dxf"); print("ok", base, "unplaced notes:", unplaced)
