"""solid3d.py - tiny exact hidden-line engine for orthographic/axonometric views of convex solids (boxes, prisms) -> 2D vector lines for DXF.
Method: pairwise separating-axis test gives an exact front/back partial order (valid for disjoint convex solids), topological sort, then each solid's
visible edges = its front-facing edges minus the union of the 2D footprints of every solid in front (shapely). No pixel rendering, no depth-sort artefacts.
Views: 'iso' viewer at (+x,-y,+z); 'plan' looking down; any vector via View(v, P).  World: x right, y into page, z up. Units mm."""
import math, itertools
import numpy as np
from shapely.geometry import Polygon, LineString, MultiPolygon
from shapely.ops import unary_union

def unit(v): v = np.array(v, float); return v / np.linalg.norm(v)

class View:
    def __init__(self, kind="iso"):
        self.kind = kind
        if kind == "iso":
            a = math.radians(30); self.v = unit((1, -1, 1)); self.ex = np.array((math.cos(a), -math.sin(a))); self.ey = np.array((math.cos(a), math.sin(a)))
        elif kind == "plan": self.v = np.array((0, 0, 1.0)); self.ex = np.array((1.0, 0)); self.ey = np.array((0, 1.0))
        elif kind == "front": self.v = np.array((0, -1.0, 0)); self.ex = np.array((1.0, 0)); self.ey = np.array((0, 0))
        else: raise ValueError(kind)
    def P(self, p):
        p = np.asarray(p, float)
        if self.kind == "front": return (p[0], p[2])
        if self.kind == "plan": return (p[0], p[1])
        q = p[0] * self.ex + p[1] * self.ey; return (q[0], q[1] + p[2])

class Solid:
    """oriented box. center c; axes a (length), s (width), u (depth) orthonormal; dims L, W, D. name/kind free. style: solid|dashed."""
    def __init__(self, name, kind, c, a, s, u, L, W, D, style="solid", grain=True, cyl=False):
        self.name, self.kind, self.style, self.grain, self.cyl = name, kind, style, grain, cyl
        self.c = np.array(c, float); self.a, self.s, self.u = unit(a), unit(s), unit(u); self.L, self.W, self.D = L, W, D
        self.V = np.array([self.c + sa * L / 2 * self.a + ss * W / 2 * self.s + su * D / 2 * self.u for sa in (-1, 1) for ss in (-1, 1) for su in (-1, 1)])
        # faces: (vertex indices ccw seen from outside, outward normal)
        idx = lambda sa, ss, su: ((sa > 0) * 4 + (ss > 0) * 2 + (su > 0))
        self.faces = []
        for ax, (n, others) in enumerate(((self.a, (self.s, self.u)), (self.s, (self.a, self.u)), (self.u, (self.a, self.s)))):
            for sg in (-1, 1):
                self.faces.append((ax, sg, sg * n))
    def face_pts(self, ax, sg):
        d = [self.L, self.W, self.D]; ax_v = [self.a, self.s, self.u]
        o = [i for i in range(3) if i != ax]; c = self.c + sg * d[ax] / 2 * ax_v[ax]
        p, q = ax_v[o[0]] * d[o[0]] / 2, ax_v[o[1]] * d[o[1]] / 2
        return [c - p - q, c + p - q, c + p + q, c - p + q]

def box_between(name, kind, p0, p1, W, D, up=(0, 0, 1), **kw):
    """box along p0->p1, width W (horizontal-ish), depth D toward 'up'; p0,p1 are centre-line points of the cross-section centre."""
    p0, p1 = np.array(p0, float), np.array(p1, float); a = unit(p1 - p0); s = unit(np.cross(up, a)); u = np.cross(a, s)
    return Solid(name, kind, (p0 + p1) / 2, a, s, u, np.linalg.norm(p1 - p0), W, D, **kw)

def _sep_order(A, B, v):
    """+1 if A is in front of B, -1 if behind, 0 if no separating axis found."""
    axes = [A.a, A.s, A.u, B.a, B.s, B.u] + [np.cross(x, y) for x in (A.a, A.s, A.u) for y in (B.a, B.s, B.u)]
    for ax in axes:
        n = np.linalg.norm(ax)
        if n < 1e-6: continue
        ax = ax / n; pa, pb = A.V @ ax, B.V @ ax
        if pa.max() <= pb.min() + 1e-6:       # A on negative side
            return -1 if ax @ v > 0 else (1 if ax @ v < 0 else 0)   # A at -side: if +ax faces viewer, B is nearer
        if pb.max() <= pa.min() + 1e-6:
            return 1 if ax @ v > 0 else (-1 if ax @ v < 0 else 0)
    return 0

def order_back_to_front(solids, v):
    n = len(solids); front = [[] for _ in range(n)]; indeg = [0] * n   # edge i->j means i behind j (draw i first)
    for i in range(n):
        for j in range(i + 1, n):
            r = _sep_order(solids[i], solids[j], v)
            if r > 0: front[j].append(i); indeg[i] += 1          # i in front of j: j first
            elif r < 0: front[i].append(j); indeg[j] += 1
    import collections
    q = collections.deque(sorted([i for i in range(n) if indeg[i] == 0], key=lambda k: float(solids[k].c @ v))); out = []
    while q:
        i = q.popleft(); out.append(i)
        for j in front[i]:
            indeg[j] -= 1
            if indeg[j] == 0: q.append(j)
    if len(out) < n: out += sorted(set(range(n)) - set(out), key=lambda k: float(solids[k].c @ v))
    return out

def render_lines(solids, view, grain_mm=None, grain_n=3, emit=None):
    """returns dict class -> list of polylines [(x,y)...] in view coordinates (mm). classes: 'edge', 'grain', 'dashed'."""
    v = view.v; ordr = order_back_to_front(solids, v); P = view.P
    foot = []; edges = []; grains = []
    for sd in solids:
        polys = []; ed = []; gr = []
        for ax, sg, n in sd.faces:
            if (n @ v) <= 1e-9: continue
            pts = sd.face_pts(ax, sg); q = [P(p) for p in pts]; pg = Polygon(q)
            if pg.area < 1e-6: continue
            polys.append(pg); ed.append(LineString(q + [q[0]]))
            if sd.grain and not sd.cyl:
                along = abs(n @ sd.a) < 1e-6        # face contains the member axis -> grain lines along it
                if along:
                    d = [sd.L, sd.W, sd.D]; ax_v = [sd.a, sd.s, sd.u]; o = [i for i in range(3) if i != ax and i != 0][0]
                    for k in range(1, grain_n + 1):
                        off = (k / (grain_n + 1) - 0.5) * d[o]
                        c = sd.c + sg * d[ax] / 2 * ax_v[ax] + off * ax_v[o]; e0 = c - sd.a * sd.L / 2; e1 = c + sd.a * sd.L / 2
                        gr.append(LineString([P(e0), P(e1)]))
        foot.append(unary_union(polys) if polys else Polygon()); edges.append(ed); grains.append(gr)
    out = {"edge": [], "grain": [], "dashed": []}
    pos = {i: k for k, i in enumerate(ordr)}
    for i, sd in enumerate(solids):
        if emit is not None and not emit(sd): continue      # still occludes others, just not drawn in this pass
        nearer = [foot[j] for j in range(len(solids)) if pos[j] > pos[i] and not foot[j].is_empty]
        occl = unary_union(nearer).buffer(0.01) if nearer else None
        def add(lines, cls):
            for ln in lines:
                g = ln.difference(occl) if (occl is not None and sd.style == "solid") else ln
                if g.is_empty: continue
                for gg in (g.geoms if hasattr(g, "geoms") else [g]):
                    if gg.geom_type == "LineString" and gg.length > 0.5: out["dashed" if sd.style == "dashed" else cls].append(list(gg.coords))
        add(edges[i], "edge"); add(grains[i], "grain")
    return out

def export_obj(solids, path):
    """Closed, watertight OBJ: 8 shared vertices per box, 6 quads, outward counter-clockwise winding. Only call when the user asked for a 3D model."""
    with open(path, "w") as f:
        off = 1
        for sd in solids:
            f.write(f"o {sd.name.replace(' ', '_')}\n"); vid = {}; verts = []; faces = []
            def vi(p):
                k = tuple(np.round(p, 3))
                if k not in vid: vid[k] = len(verts); verts.append(p)
                return vid[k]
            for ax, sg, n in sd.faces:
                q = sd.face_pts(ax, sg); nrm = np.cross(q[1] - q[0], q[3] - q[0])
                if nrm @ n < 0: q = q[::-1]
                faces.append([vi(p) for p in q])
            for p in verts: f.write("v %.2f %.2f %.2f\n" % tuple(p))
            for fc in faces: f.write("f " + " ".join(str(off + i) for i in fc) + "\n")
            off += len(verts)


def render_classed(solids, view, grain_mm=None, grain_n=3, emit=None, tol=0.05):
    """Like render_lines but every visible piece is CLASSED for the lineweight hierarchy (Ching, Design Drawing ch.6):
      'outline' = figure silhouette (solid meets void / whole-figure outer boundary)  -> heaviest
      'sil'     = member outline against another member (spatial edge between members)
      'crease'  = interior corner of one member (planar edge)
      'grain'   = surface line (lightest)       'dashed' = hidden
    returns list of dict(pts, cls, t (0 far..1 near), member_w (model mm, min(W,D)), name).  Caller maps cls->width via lineweights.width_for()."""
    v = view.v; ordr = order_back_to_front(solids, v); P = view.P
    foot = []; edges = []; grains = []
    for sd in solids:
        polys = []; ed = []; gr = []
        for ax, sg, n in sd.faces:
            if (n @ v) <= 1e-9: continue
            pts = sd.face_pts(ax, sg); q = [P(p) for p in pts]; pg = Polygon(q)
            if pg.area < 1e-6: continue
            polys.append(pg); ed.append(LineString(q + [q[0]]))
            if sd.grain and not sd.cyl and abs(n @ sd.a) < 1e-6:
                d = [sd.L, sd.W, sd.D]; ax_v = [sd.a, sd.s, sd.u]; o = [i for i in range(3) if i != ax and i != 0][0]
                for k in range(1, grain_n + 1):
                    off = (k / (grain_n + 1) - 0.5) * d[o]
                    c = sd.c + sg * d[ax] / 2 * ax_v[ax] + off * ax_v[o]
                    gr.append(LineString([P(c - sd.a * sd.L / 2), P(c + sd.a * sd.L / 2)]))
        foot.append(unary_union(polys) if polys else Polygon()); edges.append(ed); grains.append(gr)
    pos = {i: k for k, i in enumerate(ordr)}; n_s = max(1, len(solids) - 1)
    visible_sol = [i for i, sd in enumerate(solids) if emit is None or emit(sd)]
    # figure silhouette = outer boundary of union of visible members' visible footprint
    fig = unary_union([foot[i].buffer(0.01) for i in visible_sol if not foot[i].is_empty]) if visible_sol else Polygon()
    figb = fig.boundary
    out = []
    for i in visible_sol:
        sd = solids[i]; t = pos[i] / n_s
        nearer = [foot[j] for j in range(len(solids)) if pos[j] > pos[i] and not foot[j].is_empty]
        occl = unary_union(nearer).buffer(0.01) if nearer else None
        mb = foot[i].boundary; mw = min(sd.W, sd.D)
        def pieces(lines, base_cls):
            for ln in lines:
                g = ln.difference(occl) if (occl is not None and sd.style == "solid") else ln
                if g.is_empty: continue
                for gg in (g.geoms if hasattr(g, "geoms") else [g]):
                    if gg.geom_type != "LineString" or gg.length <= 0.5: continue
                    if sd.style == "dashed": cls = "dashed"
                    elif base_cls == "grain": cls = "grain"
                    else:
                        mid = gg.interpolate(0.5, normalized=True)
                        cls = "outline" if figb.distance(mid) < tol + 0.02 else ("sil" if mb.distance(mid) < tol else "crease")
                    out.append(dict(pts=list(gg.coords), cls=cls, t=t, member_w=mw, name=sd.name))
        pieces(edges[i], "edge"); pieces(grains[i], "grain")
    return out
