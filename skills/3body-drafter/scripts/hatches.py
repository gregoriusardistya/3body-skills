"""hatches.py - material fills as REAL VECTOR geometry (clipped with shapely), so they render identically in AutoCAD, ZwCAD, Rhino, PDF.
Why vector: DXF pattern-hatches depend on the viewer's .pat library (AR-CONC renders blank in ezdxf/matplotlib). Vector fills are deterministic.
Conventions (sources in references/standards-iso.md): ISO 128-3 cl.7 hatch = thin lines, 45 deg, meaning stated on sheet; AutoCAD/ANSI names are CAD-library
conventions, not ISO: ANSI31 iron/general masonry, ANSI32 steel, ANSI33 bronze-brass-copper, ANSI34 plastic, AR-CONC concrete (dots + open triangles), AR-SAND sand dots.
Each fill(msp, poly, S) takes poly = list of (x,y) (no arcs; flatten arcs first with flatten()) and S = drawing scale (1:S). Spacing is in PAPER mm x S."""
import math, random
from shapely.geometry import Polygon, LineString, MultiLineString, Point, box
from shapely.ops import unary_union, voronoi_diagram
from shapely import affinity

LAYER = "A-HATCH"
def flatten(pts, seg=12):
    """polyline with bulges [(x,y,b)...] -> plain vertex list (closed)."""
    out = []; n = len(pts)
    for i in range(n):
        x0, y0, b = (pts[i] + (0,))[:3]; x1, y1 = pts[(i + 1) % n][:2]
        out.append((x0, y0))
        if b:
            d = math.hypot(x1 - x0, y1 - y0); th = 4 * math.atan(b); R = d / (2 * math.sin(abs(th) / 2))
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2; h = R * math.cos(th / 2) * (1 if b > 0 else -1)
            cx, cy = mx - h * (y1 - y0) / d, my + h * (x1 - x0) / d
            a0 = math.atan2(y0 - cy, x0 - cx)
            for k in range(1, seg):
                a = a0 + th * k / seg; out.append((cx + R * math.cos(a), cy + R * math.sin(a)))
    return out

def _lines(msp, geom, layer=LAYER):
    if geom.is_empty: return
    gs = geom.geoms if hasattr(geom, "geoms") else [geom]
    for g in gs:
        if g.geom_type == "LineString": msp.add_lwpolyline(list(g.coords), dxfattribs={"layer": layer})
        elif g.geom_type == "MultiLineString": _lines(msp, g, layer)

def _dot(msp, x, y, r, layer=LAYER):
    c = msp.add_circle((x, y), r, dxfattribs={"layer": layer})
    h = msp.add_hatch(color=7, dxfattribs={"layer": layer}); h.paths.add_edge_path().add_arc((x, y), r, 0, 360)

def parallel(poly, S, spacing_mm, angle_deg, layer=LAYER, msp=None, phase=0.0):
    P = Polygon(poly); minx, miny, maxx, maxy = P.bounds; diag = math.hypot(maxx - minx, maxy - miny)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2; sp = spacing_mm * S; n = int(diag / sp) + 2; out = []
    for i in range(-n, n + 1):
        off = (i + phase) * sp
        l = LineString([(cx - diag, cy + off), (cx + diag, cy + off)]); l = affinity.rotate(l, angle_deg, origin=(cx, cy))
        out.append(l.intersection(P))
    for g in out: _lines(msp, g, layer)

def concrete(msp, poly, S, seed=7, density=1.0, layer=LAYER):
    """AR-CONC look: fine dots + open triangles, random but seeded (reproducible). Dot r=0.18 mm paper, triangle side 1.1-1.9 mm paper."""
    rnd = random.Random(seed); P = Polygon(poly).buffer(-0.25 * S); minx, miny, maxx, maxy = Polygon(poly).bounds
    area_mm2 = Polygon(poly).area / (S * S); n_dot = int(area_mm2 * 0.10 * density); n_tri = int(area_mm2 * 0.022 * density)
    for _ in range(n_dot):
        x, y = rnd.uniform(minx, maxx), rnd.uniform(miny, maxy)
        if P.contains(Point(x, y)): _dot(msp, x, y, 0.16 * S, layer)
    for _ in range(n_tri):
        x, y = rnd.uniform(minx, maxx), rnd.uniform(miny, maxy); s = rnd.uniform(1.1, 1.9) * S; a = rnd.uniform(0, 2 * math.pi)
        t = Polygon([(x + s * 0.6 * math.cos(a + k * 2.094 + rnd.uniform(-.2, .2)), y + s * 0.6 * math.sin(a + k * 2.094 + rnd.uniform(-.2, .2))) for k in range(3)])
        if P.contains(t): msp.add_lwpolyline(list(t.exterior.coords), dxfattribs={"layer": layer})

def concrete_rc(msp, poly, S, layer=LAYER, seed=7):
    """reinforced / structural concrete: AR-CONC + one family of thin 45 deg lines (Swiss practice: AR-CONC + ANSI37/31 overlay)."""
    concrete(msp, poly, S, seed=seed, density=0.8, layer=layer); parallel(poly, S, 4.0, 45, layer, msp)

def sand_spesi(msp, poly, S, seed=3, layer=LAYER):
    """AR-SAND / spesi (mortar bed): random dots only."""
    rnd = random.Random(seed); P = Polygon(poly).buffer(-0.2 * S); minx, miny, maxx, maxy = Polygon(poly).bounds
    for _ in range(int(Polygon(poly).area / (S * S) * 0.22)):
        x, y = rnd.uniform(minx, maxx), rnd.uniform(miny, maxy)
        if P.contains(Point(x, y)): _dot(msp, x, y, 0.12 * S, layer)

def trasram(msp, poly, S, layer=LAYER):
    """Indonesian trasram (waterproof plaster): dense crossed 45 deg lines, 1.2 mm paper. LOCAL CONVENTION - label in legend."""
    parallel(poly, S, 1.2, 45, layer, msp); parallel(poly, S, 1.2, 135, layer, msp)

def batu_kali(msp, poly, S, seed=11, size_mm=7.5, layer=LAYER):
    """Rubble / river-stone (batu kali, batu belah): irregular rounded stone outlines from a jittered Voronoi, mortar joints as gaps. LOCAL CONVENTION."""
    rnd = random.Random(seed); P = Polygon(poly); minx, miny, maxx, maxy = P.bounds; st = size_mm * S
    pts = [(x + rnd.uniform(-.35, .35) * st, y + rnd.uniform(-.35, .35) * st) for x in [minx - st + i * st for i in range(int((maxx - minx) / st) + 4)] for y in [miny - st + j * st * 0.85 for j in range(int((maxy - miny) / (st * 0.85)) + 4)]]
    from shapely.geometry import MultiPoint
    cells = voronoi_diagram(MultiPoint(pts), envelope=box(minx - 2 * st, miny - 2 * st, maxx + 2 * st, maxy + 2 * st))
    for c in cells.geoms:
        g = c.buffer(-0.45 * S).buffer(0.9 * S).buffer(-0.45 * S).intersection(P.buffer(-0.0))
        if g.is_empty: continue
        for gg in (g.geoms if hasattr(g, "geoms") else [g]):
            if gg.geom_type == "Polygon" and gg.area > 0.6 * S * S: msp.add_lwpolyline(list(gg.exterior.coords), dxfattribs={"layer": layer})

def brick_sni(msp, poly, S, layer=LAYER):
    """Bata merah dinding (brick wall in section): 45 deg lines 2.5 mm paper (ANSI31 family; ISO: simple hatching). Alternate direction vs neighbour: use angle=135."""
    parallel(poly, S, 2.5, 45, layer, msp)

def steel_thin(msp, poly, S, layer=LAYER):
    """steel plate/profile: thin section (< 2 mm paper) -> solid black (ISO 128-3 cl.7); wide -> ANSI32-like paired 45 deg."""
    P = Polygon(poly); w = min(P.bounds[2] - P.bounds[0], P.bounds[3] - P.bounds[1]) / S
    if w < 2.2:
        h = msp.add_hatch(color=7, dxfattribs={"layer": layer}); h.paths.add_polyline_path(poly, is_closed=True)
    else:
        parallel(poly, S, 2.0, 45, layer, msp); parallel(poly, S, 2.0, 45, layer, msp, phase=0.12)

def timber_end(msp, rect, S, rings=True, layer=LAYER):
    """timber cut ACROSS grain: diagonal cross + (optional) annual-ring arcs. rect=(x0,y0,x1,y1)."""
    x0, y0, x1, y1 = rect
    msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": layer}); msp.add_line((x0, y1), (x1, y0), dxfattribs={"layer": layer})
    if rings:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 - (y1 - y0) * 0.12; w = min(x1 - x0, y1 - y0)
        for k, f in enumerate((0.16, 0.30, 0.44)):
            r = w * f
            if r > 1.2 * S:
                a = msp.add_arc((cx, cy), r, 20, 160, dxfattribs={"layer": layer}); a2 = msp.add_arc((cx, cy), r * 1.12, 200, 340, dxfattribs={"layer": layer})

def timber_long(msp, poly, S, grain_deg=0, layer=LAYER):
    """timber cut ALONG grain: thin parallel lines in grain direction, 2.2 mm paper, slightly wavy not needed at 1:5-1:20."""
    parallel(poly, S, 2.2, grain_deg, layer, msp)

def insulation_wool(msp, p1, p2, thick, S, layer=LAYER):
    """batt insulation squiggle along p1->p2 (width=thick)."""
    L = math.dist(p1, p2); ux, uy = (p2[0]-p1[0])/L, (p2[1]-p1[1])/L; nx, ny = -uy, ux; loop = thick * 1.6; n = max(2, int(L / loop)); pts = []
    for i in range(n * 16 + 1):
        t = i / (n * 16); a = t * n * 2 * math.pi; off = thick / 2 * (1 + math.sin(a)); pts.append((p1[0] + ux * L * t + nx * off, p1[1] + uy * L * t + ny * off))
    msp.add_lwpolyline(pts, dxfattribs={"layer": layer})

def earth(msp, poly, S, layer=LAYER):
    parallel(poly, S, 3.0, 45, layer, msp); parallel(poly, S, 9.0, 0, layer, msp)

def gravel(msp, poly, S, seed=5, layer=LAYER):
    rnd = random.Random(seed); P = Polygon(poly).buffer(-0.5 * S); minx, miny, maxx, maxy = Polygon(poly).bounds
    for _ in range(int(Polygon(poly).area / (S * S) * 0.035)):
        x, y = rnd.uniform(minx, maxx), rnd.uniform(miny, maxy); r = rnd.uniform(0.5, 1.0) * S
        if P.contains(Point(x, y)): msp.add_circle((x, y), r, dxfattribs={"layer": layer})

def concrete_line(msp, poly, S, **kw): parallel(poly, S, 3.0, 45, LAYER, msp)          # office-legend style (e.g. SPA5 J03): 45deg lines
def precast_line(msp, poly, S, **kw): parallel(poly, S, 2.0, 45, LAYER, msp)           # precast: same family, closer spacing
FILLS = {"concrete_line": concrete_line, "precast_line": precast_line, "concrete": concrete, "concrete_rc": concrete_rc, "spesi": sand_spesi, "trasram": trasram, "batu_kali": batu_kali, "bata": brick_sni,
         "steel": steel_thin, "earth": earth, "gravel": gravel}
def fill(msp, material, poly, S, **kw):
    FILLS[material](msp, poly, S, **kw)

# ---- AutoCAD/ZWCAD/Rhino .pat export (own definitions; paper-neutral, drawing units = mm at 1:1, scale in the hatch dialog = 1:S) ----
# v1 file was suspected corrupt: a ';' inside a description starts a comment, LF-only endings, no final newline. Rules now enforced by pat_check.py:
# ASCII only | CRLF line ends | ends with CRLF | '*NAME,description' name <=31 chars, no spaces, upper case | description has no ';' and no extra commas | each line 'angle,x,y,dx,dy[,dash,gap...]'
# | dash/gap lengths finite, sum>0 | file begins with a ';' comment line (allowed) naming the units.
PATTERNS = [   # (name, description, [lines])  line = (angle, x, y, dx, dy, dashes...)
    ("3B-TRASRAM", "Trasram dense cross 45 and 135 deg", [(45, 0, 0, 0, 3.0), (135, 0, 0, 0, 3.0)]),
    ("3B-BATA", "Bata merah 45 deg", [(45, 0, 0, 0, 6.0)]),
    ("3B-KAYU-SERAT", "Kayu memanjang serat", [(0, 0, 0, 0, 5.5)]),
    ("3B-SPESI", "Spesi dots", [(0, 0, 0, 0, 2.4, 0.2, -2.2), (0, 1.2, 1.2, 0, 2.4, 0.2, -2.2)]),
    ("3B-BETON-STRIP", "Beton 45 deg lines and stipple (use AR-CONC if present)", [(45, 0, 0, 0, 8.0), (0, 0, 0, 0, 3.5, 0.2, -3.3), (0, 1.75, 1.75, 0, 3.5, 0.2, -3.3)]),
    ("3B-TANAH", "Tanah 45 deg plus horizontal", [(45, 0, 0, 0, 6.0), (0, 0, 0, 0, 18.0)]),
]
def pat_text():
    out = [";; 3BODY LABS hatch patterns. Units: drawing units = mm. Load: HATCH > Custom > pick this file, or copy to the CAD support path."]
    for n, d, ls in PATTERNS:
        out.append(f"*{n},{d}")
        for l in ls: out.append(",".join(("%g" % v) for v in l))
    return "\r\n".join(out) + "\r\n"
def write_pat(path):
    with open(path, "w", newline="", encoding="ascii") as f: f.write(pat_text())
