"""detailkit.py - draw construction details at a chosen detail scale inside a sheet of another scale (mixed 1:5 / 1:10 on one sheet).
Geometry is in REAL mm and multiplied by k = sheet_scale / detail_scale; text/hatch/line sizes stay in PAPER mm x sheet scale, so they never shrink.
Dimensions show real mm via dimlfac = 1/k."""
import math
from dxfkit import *
import hatches as H
from shapely.geometry import Polygon

class Detail:
    def __init__(self, msp, sh, origin, detail_scale):
        self.msp, self.sh, self.o, self.ds = msp, sh, origin, detail_scale
        self.k = sh.S / detail_scale; self.S = sh.S
    def p(self, x, y): return (self.o[0] + x * self.k, self.o[1] + y * self.k)
    def pl(self, pts): return [self.p(*q) for q in pts]
    # --- primitives, all on named layers
    def poly(self, pts, layer, close=True):
        return self.msp.add_lwpolyline(self.pl(pts), close=close, dxfattribs={"layer": layer})
    def rect(self, x0, y0, x1, y1, layer): return self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer)
    def line(self, a, b, layer): return self.msp.add_line(self.p(*a), self.p(*b), dxfattribs={"layer": layer})
    def circle(self, c, r, layer): return self.msp.add_circle(self.p(*c), r * self.k, dxfattribs={"layer": layer})
    def hatch_long(self, pts, grain_deg): H.timber_long(self.msp, self.pl(pts), self.S, grain_deg)
    def hatch_end(self, x0, y0, x1, y1, rings=True):
        a, b = self.p(x0, y0), self.p(x1, y1); H.timber_end(self.msp, (a[0], a[1], b[0], b[1]), self.S, rings)
    def fill(self, mat, pts, **kw): H.fill(self.msp, mat, self.pl(pts), self.S, **kw)
    def solid(self, pts):
        h = self.msp.add_hatch(color=7, dxfattribs={"layer": "A-STRC-INSERT"}); h.paths.add_polyline_path(self.pl(pts), is_closed=True)
    def dim(self, p1, p2, dist=0, angle=None, align=True):
        a, b = self.p(*p1), self.p(*p2)
        if angle is None: dim_aligned(self.msp, self.sh, a, b, dist * self.k if dist else dist, lfac=1 / self.k)
        else:
            base = (a[0] + dist * self.k, a[1]) if angle == 90 else (a[0], a[1] + dist * self.k)
            dim_linear(self.msp, self.sh, base, a, b, angle, lfac=1 / self.k)
    def note(self, lines, target, shoulder=None, side=None, arrow=False, prio=0):
        """register a note: target in real mm. Placement/leader routing is done by annotate.Annotator in place_notes() (shoulder is ignored: kept only for old call sites)."""
        if not hasattr(self, "_notes"): self._notes = []
        t = self.p(*target); self._notes.append(((t[0] / self.S, t[1] / self.S), lines, "arrow" if arrow else "dot", side, prio))
    def place_notes(self, figure_box_real, region_paper, col_gap=7.0):
        """figure_box_real=(x0,y0,x1,y1) real mm incl. dimension zone; region_paper=(x0,y0,x1,y1) paper mm the notes may use. Draws leaders; returns list of unplaced notes (must be empty)."""
        import annotate as A
        fx0, fy0 = self.p(figure_box_real[0], figure_box_real[1]); fx1, fy1 = self.p(figure_box_real[2], figure_box_real[3])
        ann = A.Annotator(self.sh, (fx0 / self.S, fy0 / self.S, fx1 / self.S, fy1 / self.S), region_paper, col_gap=col_gap); ann.collect_obstacles(self.msp); ann.collect_lines(self.msp)
        for t, lines, kind, side, prio in getattr(self, "_notes", []): ann.add(t, lines, kind, side, prio)
        bad = ann.place(); ann.draw(self.msp); self._notes = []
        return [n.lines for n in bad]
    def axis(self, a, b): self.line(a, b, "A-GRID")
    def brk(self, a, b, amp=14, n=3):
        pa, pb = self.p(*a), self.p(*b); zigzag(self.msp, pa, pb, amp=amp * self.k, n=n)
    def member_break(self, a0, a1, p_top, p_cut, grain_deg=None, layer="A-STRC-TIMB", ext_mm=3.0, zig_mm=1.6, axis="v"):
        """CORRECT break of a member (ISO 128 line types C/D, narrow). a0<a1 = coordinates ACROSS the member, p_top -> p_cut = along it
        (axis 'v': vertical member, a = x, p = y; axis 'h': horizontal member, a = y, p = x). Sides run to the break; hatch is CLIPPED at the break path;
        the thin break line extends ext_mm (paper) past both faces. Never draw a wiggle that only spans the member width."""
        k = self.k; ext = ext_mm * self.S / k; amp = zig_mm * self.S / k; ac = (a0 + a1) / 2; w = (a1 - a0) * 0.12
        sg = 1 if p_cut >= p_top else -1
        M = (lambda a, p: (a, p)) if axis == "v" else (lambda a, p: (p, a))
        path = [(a0 - ext, p_cut), (ac - 2 * w, p_cut), (ac - w, p_cut + sg * amp), (ac + w, p_cut - sg * amp), (ac + 2 * w, p_cut), (a1 + ext, p_cut)]
        inner = [q for q in path if a0 <= q[0] <= a1]
        region = [(a0, p_top), (a1, p_top), (a1, p_cut)] + inner[::-1] + [(a0, p_cut)]
        self.line(M(a0, p_top), M(a0, p_cut), layer); self.line(M(a1, p_top), M(a1, p_cut), layer)
        self.msp.add_lwpolyline(self.pl([M(*q) for q in path]), dxfattribs={"layer": "A-ANNO-BREAK"})
        g = grain_deg if grain_deg is not None else (90 if axis == "v" else 0)
        self.hatch_long([M(*q) for q in region], g)
        return region
    def title(self, pos, num, title, extra=""):
        detail_title(self.msp, self.sh, self.p(*pos), num, title, f"1:{self.ds}", extra)

def rot(pts, ang_deg, about=(0, 0)):
    a = math.radians(ang_deg); c, s = math.cos(a), math.sin(a)
    return [(about[0] + (x - about[0]) * c - (y - about[1]) * s, about[1] + (x - about[0]) * s + (y - about[1]) * c) for x, y in pts]

def slope_rect(p0, length, thick, ang_deg):
    """rectangle starting at p0 (bottom-left in the member's own frame), extending along ang_deg for length, thickness perpendicular (left of travel)."""
    a = math.radians(ang_deg); ux, uy = math.cos(a), math.sin(a); nx, ny = -uy, ux
    return [p0, (p0[0] + ux * length, p0[1] + uy * length), (p0[0] + ux * length + nx * thick, p0[1] + uy * length + ny * thick), (p0[0] + nx * thick, p0[1] + ny * thick)]
