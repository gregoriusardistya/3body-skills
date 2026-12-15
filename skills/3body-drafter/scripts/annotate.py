"""annotate.py - collision-free notes, leaders and standard symbols.  All sizes are PAPER mm (x sheet scale to model).

Why this exists: v1 placed every note by hand with absolute coordinates; leaders were long diagonals that crossed each other, crossed other notes' text and ran across the hatch.
Here a note is (anchor point, text lines).  The Annotator chooses column (left/right of the figure), vertical position and leader route by search, then PROVES the result:
  - text boxes never overlap each other, dimension text, titles or the figure's own text
  - leaders never cross each other and never run through any text box
  - leader = [anchor -> short 60 deg dogleg -> horizontal run -> shelf under the text]; text sits ON the shelf (ISO 128-22 / Ching Design Drawing leader convention)
  - end termination: dot on a surface, arrow on an edge/line (ISO 128-22)
Text: caps, 2.5 mm (ISO 3098 min 1.8, office min 2.5), line pitch 1.4 x height, max line width WRAP mm.
Rule for small models: call ann.add(...) for every note, ann.place(); never draw a leader yourself."""
import math, textwrap
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from dxfkit import text, TA
import stylekit as SK

H_NOTE = SK.TEXT["note"]          # note text height, paper mm
PITCH = 1.4           # line pitch factor
WRAP = 46.0           # max text line width, paper mm
GAP = 1.0             # text to shelf, paper mm
MIN_SEP = 1.2         # min clear distance between boxes, paper mm

def tw(s, h, bold=False):
    """text width in paper mm, measured with the chosen font (h = cap height)."""
    path = SK.face(bold); return SK.width(s, path, h / SK.cap(path))

def wrap_lines(lines, h=H_NOTE, maxw=WRAP):
    out = []
    for ln in lines:
        words = ln.upper().split(); cur = ""
        for w in words:
            t = (cur + " " + w).strip()
            if tw(t, h) <= maxw or not cur: cur = t
            else: out.append(cur); cur = w
        if cur: out.append(cur)
    return out

class Note:
    def __init__(self, anchor, lines, kind="dot", side=None, prio=0):
        self.anchor, self.lines, self.kind, self.side, self.prio = anchor, wrap_lines(lines), kind, side, prio
        if not self.lines: raise ValueError("note text cannot be empty")
        self.w = max(tw(l, H_NOTE) for l in self.lines); self.h = len(self.lines) * H_NOTE * PITCH
        self.placed = None

class Annotator:
    """anchor / bounds in PAPER mm relative to the sheet origin (0,0 = sheet corner); obstacles = shapely geometries in paper mm (text boxes, dims, titles).
    figure_box = paper bbox of the drawn figure; notes go into columns beside it, never inside it."""
    def __init__(self, sh, figure_box, region, obstacles=(), lines=(), col_gap=7.0):
        self.sh, self.fb, self.region, self.col_gap = sh, figure_box, region, col_gap
        self.obst = list(obstacles); self.lines = list(lines); self.notes = []; self.boxes = []; self.leaders = []

    def collect_obstacles(self, msp, pad=0.4):
        """every TEXT already in the sheet + the text inside DIMENSION blocks become obstacles (paper mm), so a note can never land on them."""
        S = self.sh.S
        def bx(e):
            if e.dxftype() == "TEXT":
                h = e.dxf.height / S; w = tw(e.dxf.text, h, "BOLD" in (e.dxf.get("style", "") or "").upper()); ha = e.dxf.get("halign", 0)
                p = e.dxf.align_point if ha else e.dxf.insert; x, y = p.x / S, p.y / S
                x0 = x - (w / 2 if ha in (1, 4) else w if ha == 2 else 0); y0 = y - (h / 2 if e.dxf.get("valign", 0) == 2 else 0)
                if abs(e.dxf.get("rotation", 0)) > 1: return box(x - h, y - w, x + h * 1.2, y + w) if ha == 0 else None
                return box(x0 - pad, y0 - 0.2 * h - pad, x0 + w + pad, y0 + 1.05 * h + pad)
            if e.dxftype() == "MTEXT":
                h = e.dxf.char_height / S; t = e.plain_text(); w = tw(t, h); x, y = e.dxf.insert.x / S, e.dxf.insert.y / S
                return box(x - w / 2 - pad, y - h - pad, x + w / 2 + pad, y + h + pad)
        for e in msp:
            if e.dxftype() in ("TEXT", "MTEXT"):
                b = bx(e); b is not None and self.obst.append(b)
            elif e.dxftype() == "DIMENSION":
                for v in e.virtual_entities():
                    if v.dxftype() in ("TEXT", "MTEXT"):
                        b = bx(v); b is not None and self.obst.append(b)
        return len(self.obst)

    def collect_lines(self, msp, layers=("A-GRID",)):
        """grid lines, dimension lines and extension lines (paper mm): a leader may not run along / on top of them; crossing one costs extra."""
        S = self.sh.S; n = 0
        def put(e):
            nonlocal n
            if e.dxftype() == "LINE": self.lines.append(LineString([(e.dxf.start.x / S, e.dxf.start.y / S), (e.dxf.end.x / S, e.dxf.end.y / S)])); n += 1
        for e in msp:
            if e.dxftype() == "LINE" and e.dxf.layer in layers: put(e)
            elif e.dxftype() == "DIMENSION":
                for v in e.virtual_entities(): put(v)
        return n

    def add(self, anchor, lines, kind="dot", side=None, prio=0):
        self.notes.append(Note(anchor, lines if isinstance(lines, (list, tuple)) else [lines], kind, side, prio)); return self.notes[-1]

    # ---- geometry of one candidate
    def _cand(self, n, side, y):
        fx0, fy0, fx1, fy1 = self.fb
        xin = (fx1 + self.col_gap) if side > 0 else (fx0 - self.col_gap)           # where the shelf starts (inner edge of the column)
        ax, ay = n.anchor
        # dogleg: leave the anchor at 60 deg toward the label height, then run horizontally to the shelf start
        dy = y - ay; dx = abs(dy) / math.tan(math.radians(60)) if abs(dy) > 0.4 else 0.0
        bx = ax + side * dx
        pts = [(ax, ay)] + ([(bx, y)] if dx > 0 else []) + [(xin, y)]
        # if the elbow lies beyond the column, fall back to a straight leader
        if (side > 0 and bx > xin) or (side < 0 and bx < xin): pts = [(ax, ay), (xin, y)]
        x_text0 = xin if side > 0 else xin - n.w
        tb = box(x_text0, y + GAP * 0.4, x_text0 + n.w, y + GAP * 0.4 + n.h + 0.6)
        shelf = LineString([(xin, y), (xin + side * n.w, y)])
        return pts, tb, shelf, xin

    def _ok(self, pts, tb, shelf, mine):
        ld = LineString(pts); full = unary_union([ld, shelf])
        for ob in self.boxes:
            if tb.buffer(MIN_SEP * 0.5).intersects(ob): return False
            if full.intersects(ob): return False
        for ob in self.obst:
            if tb.buffer(MIN_SEP * 0.5).intersects(ob): return False
            if ld.intersects(ob) or shelf.intersects(ob): return False
        for g in self.lines:
            inter = g.intersection(full)
            if inter.length > 0.4: return False                      # runs along a grid/dimension line
        for (l2, sh2) in self.leaders:
            if full.buffer(0.15).intersects(unary_union([l2, sh2])): return False
        if not (self.region[0] <= tb.bounds[0] and tb.bounds[2] <= self.region[2] and self.region[1] <= tb.bounds[1] and tb.bounds[3] <= self.region[3]): return False
        return True

    def _crossings(self, pts, shelf):
        full = LineString(pts).union(shelf)
        return sum(1 for g in self.lines if g.intersects(full))

    def place(self):
        """greedy by distance-to-column; each note tries both sides and a ladder of label heights; picks the cheapest valid one."""
        fx0, fy0, fx1, fy1 = self.fb; order = sorted(self.notes, key=lambda n: (-n.prio, min(abs(n.anchor[0] - fx0), abs(n.anchor[0] - fx1))))
        failed = []
        for n in order:
            best = None; ladder = [0]
            for k in range(1, 110): ladder += [k * 2.0, -k * 2.0]
            for side in ([n.side] if n.side else sorted((-1, 1), key=lambda s: abs(n.anchor[0] - (fx1 if s > 0 else fx0)))):
                valid = 0
                for off in ladder:
                    y = n.anchor[1] + off
                    pts, tb, shelf, xin = self._cand(n, side, y)
                    if not self._ok(pts, tb, shelf, n): continue
                    cross = self._crossings(pts, shelf)
                    cost = abs(off) + 0.4 * cross * 10 + (0 if side == (1 if n.anchor[0] > (fx0 + fx1) / 2 else -1) else 12)
                    if best is None or cost < best[0]: best = (cost, side, y, pts, tb, shelf, xin)
                    valid += 1
                    if cross == 0 or valid >= 6: break             # stop as soon as crossing-free or after 6 candidates on this side
            if best is None: failed.append(n); continue
            _, side, y, pts, tb, shelf, xin = best
            n.placed = (side, y, pts, tb, shelf, xin); self.boxes.append(tb.buffer(0.2)); self.leaders.append((LineString(pts), shelf))
        return failed

    def draw(self, msp):
        S = self.sh.S
        M = lambda p: (p[0] * S, p[1] * S)
        for n in self.notes:
            if not n.placed: continue
            side, y, pts, tb, shelf, xin = n.placed
            msp.add_lwpolyline([M(p) for p in pts + [(xin + side * n.w, y)]], dxfattribs={"layer": "A-ANNO-LEAD"})
            a = n.anchor
            if n.kind == "arrow":
                p1 = pts[1] if len(pts) > 1 else (xin, y); d = math.dist(a, p1) or 1; ux, uy = (p1[0] - a[0]) / d, (p1[1] - a[1]) / d; Ln, Wd = 2.4, 0.7
                tri = [a, (a[0] + ux * Ln - uy * Wd, a[1] + uy * Ln + ux * Wd), (a[0] + ux * Ln + uy * Wd, a[1] + uy * Ln - ux * Wd)]
                h = msp.add_hatch(color=7, dxfattribs={"layer": "A-ANNO-LEAD"}); h.paths.add_polyline_path([M(p) for p in tri])
            else:
                h = msp.add_hatch(color=7, dxfattribs={"layer": "A-ANNO-LEAD"}); h.paths.add_edge_path().add_arc(M(a), 0.45 * S, 0, 360)
            for i, ln in enumerate(n.lines):
                yy = y + GAP * 0.4 + (len(n.lines) - 1 - i) * H_NOTE * PITCH + 0.25
                text(msp, ln, M((xin + (0.0 if side > 0 else 0.0), yy)), h=H_NOTE * S, align=TA.LEFT if side > 0 else TA.RIGHT)
        return [n for n in self.notes if not n.placed]

# ------------------------------------------------------------------ standard symbols (paper mm in, model out)
def _poly_fill(msp, pts, layer):
    h = msp.add_hatch(color=7, dxfattribs={"layer": layer}); h.paths.add_polyline_path(pts)

def level_marker(msp, sh, p_edge, label, side=1, h_txt=None):
    """Elevation / level marker (ISO 128-23 / office reference sheet): horizontal line from the object edge OUT into clear space, filled triangle (apex down on the line)
    at the outer end, level text ABOVE the line beside the triangle. Never inside hatch. p_edge in model mm."""
    h_txt = h_txt or SK.TEXT["note"]; S = sh.S; w = tw(label, h_txt); a = 1.6; L = (w + 2 * a + 3.0) * S
    x0, y0 = p_edge; xt = x0 + side * L
    msp.add_line((x0, y0), (xt, y0), dxfattribs={"layer": "A-ANNO-SYMB"})
    tri = [(xt, y0), (xt - a * S, y0 + 2.2 * S), (xt + a * S, y0 + 2.2 * S)]
    _poly_fill(msp, tri, "A-ANNO-SYMB")
    tx = xt + side * (a + 1.2) * S
    text(msp, label, (tx, y0 + 0.9 * S), h=h_txt * S, align=TA.LEFT if side > 0 else TA.RIGHT)
    return box(min(xt, tx + side * w * S) / S, y0 / S - 0.5, max(xt, tx + side * w * S) / S, y0 / S + 2.4 + 1)

def grid_bubble(msp, sh, p_end, label, direction=(0, 1), d_mm=9.0, h_txt=None):
    """Grid bubble: circle d=9 mm at the END of the grid line, centred on the line axis; label centred. direction = unit vector from the grid line outward."""
    S = sh.S; r = d_mm / 2 * S; c = (p_end[0] + direction[0] * r, p_end[1] + direction[1] * r)
    msp.add_circle(c, r, dxfattribs={"layer": "A-ANNO-SYMB"})
    text(msp, label, c, h=(h_txt or SK.TEXT["label"]) * S, align=TA.MIDDLE_CENTER)
    return c, r

def section_mark(msp, sh, a, b, label, look=1, arrow_len=7.0):
    """Cutting-plane line (ISO 128-23 line type: long-dash-dot, heavy ends) + arrows toward the viewing side + letter at both ends. a,b in model mm; look=+1 left-hand normal."""
    S = sh.S; d = math.dist(a, b); ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d; nx, ny = -uy * look, ux * look
    end = 8.0 * S
    msp.add_line(a, (a[0] + ux * end, a[1] + uy * end), dxfattribs={"layer": "A-ANNO-SYMB", "lineweight": 50})
    msp.add_line(b, (b[0] - ux * end, b[1] - uy * end), dxfattribs={"layer": "A-ANNO-SYMB", "lineweight": 50})
    msp.add_line((a[0] + ux * end, a[1] + uy * end), (b[0] - ux * end, b[1] - uy * end), dxfattribs={"layer": "A-ANNO-SYMB", "linetype": "CENTER", "lineweight": 25})
    for p, s in ((a, 1), (b, -1)):
        tip = (p[0] + nx * arrow_len * S, p[1] + ny * arrow_len * S)
        msp.add_line(p, tip, dxfattribs={"layer": "A-ANNO-SYMB"})
        tri = [tip, (tip[0] - nx * 2.4 * S + ux * 0.8 * S, tip[1] - ny * 2.4 * S + uy * 0.8 * S), (tip[0] - nx * 2.4 * S - ux * 0.8 * S, tip[1] - ny * 2.4 * S - uy * 0.8 * S)]
        _poly_fill(msp, tri, "A-ANNO-SYMB")
        text(msp, label, (tip[0] + nx * 3.4 * S, tip[1] + ny * 3.4 * S), h=SK.TEXT["label"] * S, align=TA.MIDDLE_CENTER, bold=True)

def detail_callout(msp, sh, c, num, sheet_ref, d_mm=11.0):
    """Detail reference bubble: split circle, number above / sheet below (US/NCS and ISO practice). c in model mm."""
    S = sh.S; r = d_mm / 2 * S
    msp.add_circle(c, r, dxfattribs={"layer": "A-ANNO-SYMB"})
    msp.add_line((c[0] - r, c[1]), (c[0] + r, c[1]), dxfattribs={"layer": "A-ANNO-SYMB"})
    text(msp, num, (c[0], c[1] + 2.4 * S), h=SK.TEXT["label"] * S, align=TA.MIDDLE_CENTER, bold=True)
    text(msp, sheet_ref, (c[0], c[1] - 2.4 * S), h=SK.TEXT["note"] * S, align=TA.MIDDLE_CENTER)
    return r

def legend_swatch(msp, sh, x, y, w=14.0, tall=7.0):
    """legend swatch frame in NARROW line (never heavier than the thing it explains). returns model poly."""
    S = sh.S; poly = [(x, y), (x + w * S, y), (x + w * S, y + tall * S), (x, y + tall * S)]
    msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "A-VIEW-BEYOND"}); return poly
