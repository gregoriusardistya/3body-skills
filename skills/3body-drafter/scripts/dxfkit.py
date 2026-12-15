"""dxfkit v2: ISO-conformant drafting helpers (ezdxf). Model space = mm at 1:1; paper size x SCALE = sheet in model mm.
Standards used (see references/standards-iso.md): ISO 128-20/-22/-23/-3, ISO 5457, ISO 7200, ISO 5455, ISO 3098, ISO 129-1."""
import math, os
from pathlib import Path
import ezdxf
from ezdxf.enums import TextEntityAlignment as TA
from ezdxf.tools import pattern as _pat

T60 = math.tan(math.radians(60))
SIZES = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}   # ISO 216, landscape
import lineweights as LW
import stylekit as SK
T = SK.TEXT                      # role -> paper mm (references/standard.json)
TXT = T["nominal"]               # ISO 3098 nominal heights (mm paper)

def layers_for(size, group=None, kind="detail"):
    """layer default weights come from lineweights.policy(paper, kind) (Ching hierarchy, ISO 128-20 series). Entities may override with dxf.lineweight (see lw())."""
    P = LW.policy(size, kind); d = LW.dxf_lw
    cut, out, sil, cre, bey, sur, hid, dim, lead, sym = (d(P[k]) for k in ("cut", "outline", "sil", "crease", "beyond", "surface", "hidden", "dim", "leader", "symbol"))
    return {
        "A-STRC-CONC": (7, cut, "Continuous"), "A-STRC-TIMB": (7, cut, "Continuous"), "A-STRC-STEL": (7, out, "Continuous"),
        "A-STRC-GROUND": (7, cut, "Continuous"),
        "A-STRC-EDGE": (7, out, "Continuous"), "A-STRC-SIL": (7, sil, "Continuous"), "A-STRC-CREASE": (7, cre, "Continuous"), "A-STRC-GRAIN": (7, sur, "Continuous"),
        "A-FINI-ROOF": (7, out, "Continuous"), "A-FINI-MEMB": (7, out, "Continuous"), "A-HIDD-JOINT": (7, hid, "DASHED"),
        "A-HIDD-OVERHEAD": (7, hid, "DASHED"),
        "A-STRC-REBAR": (7, out, "Continuous"), "A-STRC-TIE": (7, hid, "Continuous"), "A-STRC-INSERT": (7, out, "Continuous"),
        "A-FINI-LINING": (7, out, "Continuous"), "A-FINI-WPROOF": (7, hid, "Continuous"), "A-MEP-DUCT": (7, out, "Continuous"),
        "A-VIEW-BEYOND": (7, bey, "Continuous"), "A-HIDD": (7, hid, "DASHED"), "A-GRID": (7, d(P["grid"]), "CENTER"),
        "A-HATCH": (7, d(P["hatch"]), "Continuous"), "A-ANNO-DIM": (7, dim, "Continuous"), "A-ANNO-TEXT": (7, dim, "Continuous"),
        "A-ANNO-LEAD": (7, lead, "Continuous"), "A-ANNO-BREAK": (7, lead, "Continuous"), "A-ANNO-TAG": (7, sym, "Continuous"), "A-ANNO-SYMB": (7, sym, "Continuous"), "A-ANNO-CUT": (7, cut, "PHANTOM"),
        "A-SHEET": (7, d(P["frame"]), "Continuous"), "A-SHEET-THIN": (7, d(P["title_inner"]), "Continuous"),
        "A-TITLE": (7, d(P["title_outer"]), "Continuous"), "A-TITLE-THIN": (7, d(P["title_inner"]), "Continuous"),
        "A-BG-GROUND": (7, LW.dxf_lw(LW.FLOOR), "Continuous"), "A-RASTER-IMAGE": (7, LW.dxf_lw(LW.FLOOR), "Continuous"),
        "A-RASTER-SHADOW": (7, LW.dxf_lw(LW.FLOOR), "Continuous"), "A-RASTER-AO": (7, LW.dxf_lw(LW.FLOOR), "Continuous"),
        "A-RASTER-DEPTH": (7, LW.dxf_lw(LW.FLOOR), "Continuous"), "A-RASTER-MASK": (7, LW.dxf_lw(LW.FLOOR), "Continuous"),
        "X-ACC-WATER": (5, out, "Continuous"), "X-ACC-VAPOR": (6, out, "Continuous"), "X-ACC-AIR": (3, out, "Continuous"),
    }

def _set_var(doc, key, val):
    cv = doc.header.custom_vars
    if cv.has_tag(key): cv.replace(key, str(val))
    else: cv.append(key, str(val))

def lw(width_mm):
    """ezdxf attribute for a per-entity ISO width: msp.add_line(a,b,dxfattribs={'layer':L,**dxfkit.lw(0.18)})"""
    return {"lineweight": LW.dxf_lw(width_mm)}

def new_doc(size="A2", scale=10, group=None, kind="detail"):
    d = ezdxf.new("R2018", setup=True)
    d.units = 4
    for n, (c, w_, lt) in layers_for(size, group, kind).items():
        d.layers.add(n, color=c, lineweight=w_, linetype=lt)
    d.header["$LTSCALE"] = scale
    d.header["$LWDISPLAY"] = 1
    SK.apply_font(d)
    return d

class Sheet:
    def __init__(self, size="A2", scale=10, frame=None, orientation="landscape"):
        """frame = the user's answer (sheet.frame); without it the build exits 2 with the question."""
        if orientation not in ("landscape", "portrait"):
            raise ValueError(f"unknown orientation {orientation!r}; use 'landscape' or 'portrait'")
        self.frame = SK.check_frame(frame); self.size, self.S, self.orientation = size, scale, orientation
        pw, ph = SIZES[size]
        if orientation == "portrait": pw, ph = ph, pw
        self.paper_mm = (pw, ph)
        self.w, self.h = pw * scale, ph * scale
        L, B, Tp, R = self.m = SK.margins(self.frame); self.l, self.o = L * scale, 10 * scale
        self.x0, self.y0, self.x1, self.y1 = L * scale, B * scale, self.w - R * scale, self.h - Tp * scale
    def th(self, k):                                         # text height in model mm
        return TXT[k] * self.S

def text(msp, s, pos, h=None, align=TA.LEFT, rot=0, bold=False):
    """ALL sheet text goes on one layer so the user can restyle it in one step."""
    h = h or T["note"] * msp.doc.header["$LTSCALE"]
    t = msp.add_text(s, height=h, rotation=rot, dxfattribs={"layer": "A-ANNO-TEXT", "style": SK.STYLE["bold" if bold else "regular"]})
    t.set_placement(pos, align=align)
    return t

def frame(msp, sh):
    """ISO 5457 frame 0.7-class line (A-SHEET) + trimmed edge (A-SHEET-THIN) + centring marks."""
    S = sh.S; L, B, Tp, R = sh.m
    _set_var(msp.doc, "3B_FRAME", sh.frame)
    _set_var(msp.doc, "3B_PAPER", "x".join(map(str, sh.paper_mm)))
    _set_var(msp.doc, "3B_ORIENTATION", sh.orientation)
    if sh.frame not in ("iso5457", "office"):          # none / user kop: we draw no frame; paper size already recorded
        return
    msp.add_lwpolyline([(0, 0), (sh.w, 0), (sh.w, sh.h), (0, sh.h)], close=True, dxfattribs={"layer": "A-SHEET-THIN"})
    msp.add_lwpolyline([(sh.x0, sh.y0), (sh.x1, sh.y0), (sh.x1, sh.y1), (sh.x0, sh.y1)], close=True, dxfattribs={"layer": "A-SHEET"})
    for (a, b) in [((sh.w / 2, 0), (sh.w / 2, B * S + 5 * S)), ((sh.w / 2, sh.h), (sh.w / 2, sh.h - Tp * S - 5 * S)),
                   ((0, sh.h / 2), (L * S + 5 * S, sh.h / 2)), ((sh.w, sh.h / 2), (sh.w - R * S - 5 * S, sh.h / 2))]:
        msp.add_line(a, b, dxfattribs={"layer": "A-SHEET"})

def title_block(msp, sh, f, kop=None):
    """ISO 7200-style block bottom right. f: dict owner,title,subtitle,doctype,status,rev,date,sheet,scale,dwgno,by."""
    kop = kop or (sh.frame[4:] if sh.frame.startswith("kop:") else None)
    if kop: return kop_import(msp, sh, kop)
    S = sh.S
    if sh.frame == "none":                             # no box: two-line title, bottom right
        line = "  ".join(str(f[k]) for k in ("dwgno", "sheet", "scale", "status", "rev", "date") if f.get(k))
        text(msp, str(f.get("title", "")), (sh.x1, sh.y0 + 7 * S), h=T["title"] * S, align=TA.RIGHT, bold=True)
        return text(msp, line, (sh.x1, sh.y0 + 1 * S), h=T["note"] * S, align=TA.RIGHT)
    w, h = 170 * S, 56 * S
    x, y = sh.x1 - w, sh.y0
    L = lambda a, b, thin=True: msp.add_line(a, b, dxfattribs={"layer": "A-TITLE-THIN" if thin else "A-TITLE"})
    msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True, dxfattribs={"layer": "A-TITLE"})
    rows = [y + 14 * S, y + 28 * S, y + 42 * S]
    for r in rows: L((x, r), (x + w, r))
    cx = [x + 58 * S, x + 96 * S, x + 134 * S]
    for c in cx: L((c, y), (c, rows[0]))
    def cell(label, val, px, py, big=False):
        text(msp, label, (px + 1.5 * S, py + 10.6 * S), h=T["floor"] * S)
        text(msp, str(val), (px + 1.5 * S, py + 2.5 * S), h=T["title" if big else "label"] * S, bold=big)
    cell("OWNER / STUDIO", f.get("owner", ""), x, rows[2])
    cell("DOCUMENT TYPE", f.get("doctype", ""), x + 96 * S, rows[2])
    cell("TITLE", f.get("title", ""), x, rows[1], big=True)
    cell("SUPPLEMENTARY TITLE", f.get("subtitle", ""), x, rows[0])
    cell("DRAWING NO.", f.get("dwgno", ""), x + 96 * S, rows[0])
    cell("SCALE", f.get("scale", ""), x, y)
    cell("STATUS", f.get("status", ""), x + 58 * S, y)
    cell("REV. / DATE", f.get("rev", "") + "  " + f.get("date", ""), x + 96 * S, y)
    cell("SHEET", f.get("sheet", "1/1"), x + 134 * S, y)
    cell("DRAWN", f.get("by", ""), x + 134 * S, rows[0])

def scale_bar(msp, sh, x, y, unit_mm, n=4, label_unit="mm"):
    """alternating black/white bar (refs 1,9). unit_mm = real length of one segment."""
    S = sh.S; hgt = 1.6 * S
    for i in range(n):
        x0 = x + i * unit_mm
        poly = [(x0, y), (x0 + unit_mm, y), (x0 + unit_mm, y + hgt), (x0, y + hgt)]
        msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "A-ANNO-SYMB"})
        if i % 2 == 0:
            hh = msp.add_hatch(color=7, dxfattribs={"layer": "A-ANNO-SYMB"}); hh.paths.add_polyline_path(poly)
    for i in range(n + 1):
        text(msp, str(int(i * unit_mm)), (x + i * unit_mm, y - 3.2 * S), h=T["note"] * S, align=TA.MIDDLE_CENTER)
    text(msp, label_unit, (x + n * unit_mm + 7 * S, y - 3.2 * S), h=T["note"] * S)

def north_arrow(msp, sh, c, r=None):
    r = r or 7 * sh.S
    msp.add_circle(c, r, dxfattribs={"layer": "A-ANNO-SYMB"})
    pts = [(c[0], c[1] + r), (c[0] - r * 0.35, c[1] - r * 0.6), (c[0], c[1] - r * 0.3), (c[0] + r * 0.35, c[1] - r * 0.6)]
    h = msp.add_hatch(color=7, dxfattribs={"layer": "A-ANNO-SYMB"}); h.paths.add_polyline_path(pts)
    text(msp, "N", (c[0], c[1] + r + 2 * sh.S), h=T["label"] * sh.S, align=TA.MIDDLE_CENTER)

def level_marker(msp, sh, p, label, side=1, length=None):
    """ref 1: filled triangle on a level line with elevation text. side=+1 text right of triangle."""
    S = sh.S; L = length or 30 * S; a = 2.2 * S
    msp.add_line((p[0], p[1]), (p[0] + side * L, p[1]), dxfattribs={"layer": "A-ANNO-SYMB"})
    tri = [(p[0], p[1]), (p[0] - a, p[1] + a * 1.6), (p[0] + a, p[1] + a * 1.6)]
    h = msp.add_hatch(color=7, dxfattribs={"layer": "A-ANNO-SYMB"}); h.paths.add_polyline_path(tri)
    msp.add_lwpolyline(tri, close=True, dxfattribs={"layer": "A-ANNO-SYMB"})
    text(msp, label, (p[0] + side * (a + 1.5 * S), p[1] + 1 * S), h=T["label"] * S, align=TA.LEFT if side > 0 else TA.RIGHT)

def grid_bubble(msp, sh, p, label, up=True):
    r = 4 * sh.S
    msp.add_circle(p, r, dxfattribs={"layer": "A-ANNO-SYMB"})
    text(msp, label, p, h=T["label"] * sh.S, align=TA.MIDDLE_CENTER)

def detail_title(msp, sh, p, num, title, scale_txt, sheet_ref=""):
    """ref 6: big number, underlined title, scale line (A5.20 SCALE 1:5)."""
    S = sh.S
    text(msp, str(num), (p[0], p[1] + 1 * S), h=T["view_number"] * S, bold=True)
    text(msp, title.upper(), (p[0] + 22 * S, p[1] + 5 * S), h=T["title"] * S, bold=True)
    msp.add_line((p[0] + 22 * S, p[1] + 2.5 * S), (p[0] + 22 * S + max(len(title), 24) * 4.0 * S, p[1] + 2.5 * S), dxfattribs={"layer": "A-ANNO-SYMB"})
    text(msp, f"{sheet_ref}  SCALE {scale_txt}".strip(), (p[0] + 22 * S, p[1] - 2 * S), h=T["label"] * S)

def note(msp, sh, text_lines, target, shoulder, side=1, dot=True, bold=False, arrow=False, upper=True):
    """ISO 128-22 style leader: inclined line from target (dot on surface / arrow on edge) to a horizontal reference line carrying the text.
    side=+1 text to the right of shoulder, -1 to the left."""
    S = sh.S; h = T["note"] * S; gap = 1.2 * S
    n = len(text_lines); width = max(len(t) for t in text_lines) * h * 0.56
    msp.add_line(target, shoulder, dxfattribs={"layer": "A-ANNO-LEAD"})
    x2 = shoulder[0] + side * width
    msp.add_line(shoulder, (x2, shoulder[1]), dxfattribs={"layer": "A-ANNO-LEAD"})
    if arrow:
        d = math.dist(target, shoulder); ux, uy = (target[0]-shoulder[0])/d, (target[1]-shoulder[1])/d; L = 3.0 * S; Wd = 0.9 * S
        tri = [target, (target[0]-ux*L - uy*Wd, target[1]-uy*L + ux*Wd), (target[0]-ux*L + uy*Wd, target[1]-uy*L - ux*Wd)]
        hh = msp.add_hatch(color=7, dxfattribs={"layer": "A-ANNO-LEAD"}); hh.paths.add_polyline_path(tri)
    elif dot:
        c = msp.add_circle(target, 0.5 * S, dxfattribs={"layer": "A-ANNO-LEAD"})
        hh = msp.add_hatch(color=7, dxfattribs={"layer": "A-ANNO-LEAD"}); e = hh.paths.add_edge_path(); e.add_arc(target, 0.5 * S, 0, 360)
    for i, t in enumerate(text_lines):
        y = shoulder[1] + gap + (n - 1 - i) * (h + 0.8 * S)
        text(msp, t.upper() if upper else t, (shoulder[0] + side * 1 * S, y), h=h, align=TA.LEFT if side > 0 else TA.RIGHT, bold=bold)

# ---- dimensions: oblique-stroke terminators (architectural, ISO 129-1), narrow lines
def dim_override(S, lfac=1.0):
    return dict(dimtxt=T["dimension"] * S, dimtsz=1.5 * S, dimasz=0, dimexe=1.8 * S, dimexo=1.2 * S, dimgap=1.0 * S, dimdec=0, dimtad=1,
                dimlfac=lfac, dimclrd=7, dimclre=7, dimclrt=7, dimdle=1.2 * S, dimtxsty=SK.STYLE["regular"])

def dim_aligned(msp, sh, p1, p2, dist, lfac=1.0):
    msp.add_aligned_dim(p1, p2, distance=dist, dimstyle="EZDXF", override=dim_override(sh.S, lfac), dxfattribs={"layer": "A-ANNO-DIM"}).render()

def dim_linear(msp, sh, base, p1, p2, angle, lfac=1.0):
    msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle="EZDXF", override=dim_override(sh.S, lfac), dxfattribs={"layer": "A-ANNO-DIM"}).render()

# ---- hatches. ezdxf library patterns AR-CONC/INSULATION render unreliably (blank/too dense) -> use own definitions.
# definition line = [angle_deg, (base_x, base_y), (offset_x, offset_y), [dash, gap, ...]] in pattern units; scaled by S.
CUSTOM = {
    "stipple":  [[0, (0, 0), (0, 5.0), [0.3, -4.7]], [0, (2.5, 2.5), (0, 5.0), [0.3, -4.7]]],
    "diag45":   [[45, (0, 0), (0, 3.0), []]],
    "diag45w":  [[45, (0, 0), (0, 6.0), []]],
    "diag135":  [[135, (0, 0), (0, 3.0), []]],
    "cross45":  [[45, (0, 0), (0, 4.0), []], [135, (0, 0), (0, 4.0), []]],
    "horiz":    [[0, (0, 0), (0, 3.0), []]],
    "dots":     [[0, (0, 0), (0, 2.5), [0.3, -2.2]], [0, (1.25, 1.25), (0, 2.5), [0.3, -2.2]]],
    "grid":     [[0, (0, 0), (0, 4.0), []], [90, (0, 0), (0, 4.0), []]],
}
# material -> list of (pattern, scale, angle). Each is a CONVENTION CHOICE; the sheet legend must state the meaning (ISO 128-3 cl.7).
HATCH = {
    "concrete":         [("diag45", 1.0), ("stipple", 1.0)],   # reinforced/in-situ concrete: diagonal + aggregate stipple (DETAIL/German convention)
    "concrete_plain":   [("diag45", 1.0)],
    "concrete_precast": [("diag45w", 1.0), ("dots", 1.0)],
    "screed_mortar":    [("dots", 1.0)],
    "steel":            [("diag45", 0.55), ("diag135", 0.55)],   # dense crossed; thin sections (<2 mm paper) -> solid black instead
    "timber":           [("diag135", 1.4)],
    "masonry":          [("cross45", 1.6)],
    "insulation":       [("cross45", 0.7)],                      # hatch fallback; prefer insulation_squiggle() for batt insulation
    "earth":            [("diag135", 1.6), ("horiz", 3.2)],
    "gravel":           [("dots", 1.6)],
    "board":            [("diag45w", 1.2)],
    "glass":            [("diag45w", 0.8)],
    "solid":            None,
}

def hatch_fill(msp, boundary, material, S, layer="A-HATCH"):
    """boundary: list of (x,y) or (x,y,bulge). Narrow-line hatch per ISO 128-23. 'solid' = thin-section black fill."""
    spec = HATCH[material]
    if spec is None:
        h = msp.add_hatch(color=7, dxfattribs={"layer": layer}); h.paths.add_polyline_path(boundary, is_closed=True); return
    for pat, f in spec:
        h = msp.add_hatch(color=7, dxfattribs={"layer": layer})
        h.set_pattern_fill("USER", scale=f * S, angle=0, definition=CUSTOM[pat])
        h.paths.add_polyline_path(boundary, is_closed=True)

def insulation_squiggle(msp, p1, p2, thick, S, loops=None, layer="A-HATCH"):
    """batt-insulation symbol (refs 2,4): continuous sine-like loop between two parallel faces, drawn along p1->p2, width = thick."""
    L = math.dist(p1, p2); ux, uy = (p2[0]-p1[0])/L, (p2[1]-p1[1])/L; nx, ny = -uy, ux
    n = loops or max(3, int(L / (thick * 0.9))); pts = []
    for i in range(n * 12 + 1):
        t = i / (n * 12); a = t * n * 2 * math.pi
        off = (thick / 2) * math.sin(a) + thick / 2; al = L * t + 0.0
        pts.append((p1[0] + ux * al + nx * off, p1[1] + uy * al + ny * off))
    msp.add_lwpolyline(pts, dxfattribs={"layer": layer})

def hatch_legend(msp, sh, x, y, S, keys=None):
    import hatches as _H
    keys = keys or [k for k in HATCH]
    for i, k in enumerate(keys):
        cx = x + (i % 4) * 62 * S; cy = y - (i // 4) * 20 * S
        box = [(cx, cy), (cx + 14 * S, cy), (cx + 14 * S, cy + 10 * S), (cx, cy + 10 * S)]
        msp.add_lwpolyline(box, close=True, dxfattribs={"layer": "A-VIEW-BEYOND"})
        if k in _H.FILLS: _H.fill(msp, k, box, S)
        elif k == "board": _H.parallel(box, S, 3.6, 45, "A-HATCH", msp)
        else: hatch_fill(msp, box, k, S)
        text(msp, k.replace("_", " ").upper(), (cx + 17 * S, cy + 3.5 * S))

# ---- geometry helpers
def bulge_for(sweep_deg): return math.tan(math.radians(sweep_deg) / 4)

def wedge_fillet(apex, r, up=True, a_deg=30):
    a = math.radians(a_deg); dd = r / math.tan(a); s = 1 if up else -1
    side = math.radians(90 - a_deg); dx, dy = dd * math.cos(side), dd * math.sin(side)
    return (apex[0] - dx, apex[1] - s * dy), (apex[0] + dx, apex[1] - s * dy), (apex[0], apex[1] - s * r / math.sin(a))

def zigzag(msp, p1, p2, amp=40, n=4, layer="A-ANNO-BREAK"):
    pts = [p1]
    for i in range(1, 2 * n):
        t = i / (2 * n)
        pts.append((p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t + (amp if i % 2 else -amp)))
    pts.append(p2)
    msp.add_lwpolyline(pts, dxfattribs={"layer": layer})

def set_look(doc, bg_rgb=None, ink_rgb=None, accent_rgb=None):
    """Record sheet look colours (r,g,b 0..255) in DXF header custom vars for export_sheet and rhino_sheet."""
    for key, val in (("3B_BG_RGB", bg_rgb), ("3B_INK_RGB", ink_rgb), ("3B_ACCENT_RGB", accent_rgb)):
        if val is not None: _set_var(doc, key, ",".join(str(int(c)) for c in val))

def add_raster_underlay(msp, sh, path, box_mm, name="underlay", layer="A-RASTER-IMAGE"):
    """Register a raster/background underlay in paper mm and draw its slot boundary on the raster layer."""
    import json
    S = sh.S; x0, y0, x1, y1 = (float(v) for v in box_mm)
    msp.add_lwpolyline([(x0 * S, y0 * S), (x1 * S, y0 * S), (x1 * S, y1 * S), (x0 * S, y1 * S)],
                       close=True, dxfattribs={"layer": layer})
    raw = msp.doc.header.custom_vars.get("3B_RASTERS") or "[]"
    try: items = json.loads(raw)
    except ValueError: items = []
    items = [it for it in items if it.get("name") != name]
    items.append({"name": name, "path": os.path.abspath(str(path)), "box_mm": [x0, y0, x1, y1], "layer": layer})
    _set_var(msp.doc, "3B_RASTERS", json.dumps(items, ensure_ascii=True))

def render(doc, w, h, png, pdf=None, dpi=80):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, LineweightPolicy, ColorPolicy
    from ezdxf.fonts import fonts
    fonts.font_manager.scan_folder(Path(os.path.dirname(SK.face())))
    S = float(doc.header.get("$LTSCALE", 10)) or 10.0
    fig = plt.figure(); ax = fig.add_axes([0, 0, 1, 1])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK,
                        lineweight_policy=LineweightPolicy.ABSOLUTE, lineweight_scaling=1.0, min_lineweight=LW.FLOOR)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=True)
    ax.set_xlim(0, w); ax.set_ylim(0, h); fig.set_size_inches(w / (25.4 * S), h / (25.4 * S))
    fig.savefig(png, dpi=dpi)
    if pdf: fig.savefig(pdf)
    plt.close(fig)

# ---- numbered-tag annotation mode (presentation sheets: refs 1,3,7) ----
def tag(msp, sh, n, c, r=None):
    r = r or 3.2 * sh.S
    msp.add_circle(c, r, dxfattribs={"layer": "A-ANNO-TAG"})
    text(msp, str(n), c, h=T["label"] * sh.S, align=TA.MIDDLE_CENTER)

def tag_leader(msp, sh, tag_pos, target):
    r = 3.2 * sh.S; d = math.dist(tag_pos, target); ux, uy = (target[0]-tag_pos[0])/d, (target[1]-tag_pos[1])/d
    msp.add_line((tag_pos[0]+ux*r, tag_pos[1]+uy*r), target, dxfattribs={"layer": "A-ANNO-LEAD"})
    h = msp.add_hatch(color=7, dxfattribs={"layer": "A-ANNO-LEAD"}); e = h.paths.add_edge_path(); e.add_arc(target, 0.45 * sh.S, 0, 360)

def key_notes(msp, sh, x, y, title, items, h_key=None):
    """legend column: title + numbered lines (tag mode)."""
    S = sh.S; h_key = h_key or T["note"]
    text(msp, title, (x, y), h=T["title"] * S, bold=True)
    for i, s in enumerate(items):
        text(msp, f"{i+1}", (x, y - (10 + 7 * i) * S), h=h_key * S, bold=True)
        text(msp, s, (x + 8 * S, y - (10 + 7 * i) * S), h=h_key * S)


def wrap(txt, n=58):
    import textwrap; return textwrap.wrap(txt, n)

def notes_block(msp, sh, x, y, title, items, n=48):
    """General notes column; wraps long lines so nothing leaves the frame."""
    S = sh.S; text(msp, title, (x, y), h=T["title"] * S, bold=True); yy = y - 9 * S
    for i, it in enumerate(items, 1):
        for j, ln in enumerate(wrap(it, n)):
            text(msp, (f"{i}  " if j == 0 else "    ") + ln, (x, yy)); yy -= 1.5 * T["note"] * S
        yy -= 1.5 * S
    return yy


# ---- user-supplied title block (kop) + stacking order ----
def kop_import(msp, sh, path, anchor="br"):
    """Place the USER'S title block (DXF, drawn in paper mm) bottom-right inside the frame, scaled by the sheet scale; text -> A-ANNO-TEXT in the chosen font, lines -> A-TITLE*.
    Returns (width, height) in paper mm. If the user gives a kop, ITS size and margins win over the defaults; check that drawings stay clear of it."""
    from ezdxf import bbox as _bb
    from ezdxf.math import Matrix44
    src = ezdxf.readfile(path); ents = list(src.modelspace()); bb = _bb.extents(ents)
    m = Matrix44.translate(-bb.extmax.x, -bb.extmin.y, 0) @ Matrix44.scale(sh.S, sh.S, sh.S) @ Matrix44.translate(sh.x1, sh.y0, 0)
    for e in ents:
        t = e.dxftype()
        if t not in ("LINE", "LWPOLYLINE", "TEXT", "MTEXT", "CIRCLE", "ARC", "HATCH", "SOLID"): continue
        c = e.copy(); c.dxf.layer = "A-ANNO-TEXT" if t in ("TEXT", "MTEXT") else ("A-TITLE" if t == "LWPOLYLINE" else "A-TITLE-THIN")
        if t in ("TEXT", "MTEXT"): c.dxf.style = SK.STYLE["regular"]
        c.transform(m); msp.add_entity(c)
    return bb.size.x, bb.size.y

_RANK = {"A-SHEET": 0, "A-TITLE": 1, "A-BG": 2, "A-RASTER": 2, "A-HATCH": 3,
         "A-ANNO-SYMB": 5, "A-ANNO-CUT": 5, "A-ANNO-DIM": 6, "A-ANNO-LEAD": 7, "A-ANNO-TAG": 7, "A-ANNO-BREAK": 7, "A-ANNO-TEXT": 8}
def stack_order(doc):
    """Z-order bottom -> top: sheet frame, title block (kop), raster/bg, hatch, drawing, symbols, dimensions, leaders, text on top. Call before saveas."""
    msp = doc.modelspace(); order = []
    for i, e in enumerate(msp):
        L = e.dxf.layer; r = next((v for k, v in _RANK.items() if L.startswith(k)), 4)
        order.append((e.dxf.handle, f"{r:02X}{i:06X}"))
    msp.set_redraw_order(order)

def set_drawing_meta(doc, kind=None, mode=None, scale=None):
    """Record drawing kind (plan/section/elevation/detail/site/roof/axonometric), mode (working|presentation), and scale."""
    if kind: _set_var(doc, "3B_KIND", str(kind).lower())
    if mode: _set_var(doc, "3B_MODE", str(mode).lower())
    if scale is not None: _set_var(doc, "3B_SCALE", str(scale))

def ground_line(msp, sh, x0, x1, y=0.0):
    """Draw heavy grade/ground line anchoring section or elevation views (Ching Ch.6; Wakita Ch.8-9)."""
    return msp.add_line((x0, y), (x1, y), dxfattribs={"layer": "A-STRC-GROUND", **lw(LW.cut_weight_for_thickness(0.3, sh.size))})

def lod_for_scale(scale):
    """Return matching scale_lod entry from standard.json for an integer or float drawing scale denominator."""
    lod = SK.STD.get("scale_lod") or {}
    if not lod: return {}
    keys = sorted((int(k), k) for k in lod)
    best = min(keys, key=lambda kv: abs(kv[0] - float(scale)))
    return dict(lod[best[1]], scale=best[0])

def checklist_for(kind, mode="working"):
    """Return drawing checklist entry from standard.json for kind and mode (working|presentation)."""
    chk = (SK.STD.get("drawing_checklists") or {}).get(str(kind).lower(), {})
    if not chk: return {}
    req_key = "required_presentation" if str(mode).lower() == "presentation" else "required_working"
    return {**chk, "mode": mode, "required": list(chk.get(req_key, []))}
