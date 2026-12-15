"""axon.py - sectional / exploded axonometric as true vector line art (ISO 128-43 axonometric; 30/30 isometric or 45/oblique cabinet).
Painter's algorithm: faces sorted far->near, filled white so hidden lines vanish. Cut faces get hatch + heavy outline.
Use Axo.to_dxf() for production DXF -> export_sheet.py PDF/SVG; save() produces PNG previews.
World axes: x right, y into the page (depth), z up."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="axon.py [outdir]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import math
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle
from matplotlib.font_manager import FontProperties
import stylekit as SK

PT_PER_MM = 72 / 25.4
LW_FLOOR = SK.STD["lineweights"]["floor_mm"] * PT_PER_MM

def _type(role, bold=False):
    """chosen font at a standard.json text role (cap height in paper mm)."""
    path = SK.face(bold); return FontProperties(fname=path, size=SK.TEXT[role] / SK.cap(path) * PT_PER_MM)

class Axo:
    def __init__(self, kind="iso", lw_cut=1.6, lw_edge=0.7, lw_hatch=0.3):
        self.kind, self.faces, self.tags = kind, [], []
        self.lw = {k: max(v, LW_FLOOR) for k, v in (("cut", lw_cut), ("edge", lw_edge), ("hatch", lw_hatch))}
        a = math.radians(30)
        self.ex = (math.cos(a), -math.sin(a)) if kind == "iso" else (1, 0)
        self.ey = (math.cos(a), math.sin(a)) if kind == "iso" else (0.35, 0.35)
    def P(self, x, y, z):
        return (x * self.ex[0] + y * self.ey[0], x * self.ex[1] + y * self.ey[1] + z)
    def depth(self, pts):
        return sum((x - y + z) if self.kind == "iso" else (-y + z) for x, y, z in pts) / len(pts)
    def face(self, pts3, kind="edge", hatch=None, fill="white"):
        self.faces.append((self.depth(pts3) + (1e-3 if kind == "cut" else 0), [self.P(*p) for p in pts3], kind, hatch, fill))
    def prism(self, poly_xy, z0, z1, cut_face=None, hatch=None, exploded=(0, 0, 0)):
        dx, dy, dz = exploded; n = len(poly_xy)
        top = [(x + dx, y + dy, z1 + dz) for x, y in poly_xy]; bot = [(x + dx, y + dy, z0 + dz) for x, y in poly_xy]
        self.face(bot); self.face(top, hatch=None)
        for i in range(n):
            j = (i + 1) % n; self.face([bot[i], bot[j], top[j], top[i]])
    def extrude_along(self, profile_xz, y0, y1, hatch="diag", exploded=(0, 0, 0)):
        dx, dy, dz = exploded; n = len(profile_xz)
        f = [(x + dx, y0 + dy, z + dz) for x, z in profile_xz]; b = [(x + dx, y1 + dy, z + dz) for x, z in profile_xz]
        self.face(b)
        for i in range(n):
            j = (i + 1) % n; self.face([f[i], f[j], b[j], b[i]])
        self.face(f, kind="cut", hatch=hatch)
    def tag(self, n, world_pt, off=(40, 40)):
        self.tags.append((n, self.P(*world_pt), off))
    def to_dxf(self, doc, sh, origin=(0, 0), scale_factor=1.0):
        """Write categorized DXF polylines, vector cut hatches, and tags into doc.modelspace()."""
        import dxfkit, hatches
        msp = doc.modelspace(); ox, oy = origin; k = scale_factor; S = sh.S
        M = lambda p: (ox + p[0] * k, oy + p[1] * k)
        for _, pts, kind, hatch, _ in sorted(self.faces, key=lambda f: f[0]):
            mpts = [M(p) for p in pts]
            layer = "A-STRC-CONC" if kind == "cut" else "A-STRC-EDGE"
            msp.add_lwpolyline(mpts, close=True, dxfattribs={"layer": layer})
            if hatch: hatches.parallel(mpts, S, 3.0, 45, "A-HATCH", msp)
        for n, p, (tx, ty) in self.tags:
            tp = M(p); lp = M((p[0] + tx, p[1] + ty))
            dxfkit.tag(msp, sh, n, lp); dxfkit.tag_leader(msp, sh, lp, tp)
        dxfkit.stack_order(doc)
    def save(self, base, title=None, dpi=200, size_mm=(420, 297), formats=("png",)):
        fig = plt.figure(figsize=(size_mm[0] / 25.4, size_mm[1] / 25.4)); ax = fig.add_axes([0.04, 0.04, 0.92, 0.92]); ax.set_aspect("equal"); ax.axis("off")
        all_xy = [p for _, pts, *_ in self.faces for p in pts] + [(x + ox, y + oy) for _, (x, y), (ox, oy) in self.tags]
        span = max((max(p[0] for p in all_xy) - min(p[0] for p in all_xy)), (max(p[1] for p in all_xy) - min(p[1] for p in all_xy)), 1.0) if all_xy else 1000.0
        tag_r = span * 0.014
        for _, pts, kind, hatch, fill in sorted(self.faces, key=lambda f: f[0]):
            ax.add_patch(Polygon(pts, closed=True, facecolor=fill, edgecolor="black", linewidth=self.lw["cut"] if kind == "cut" else self.lw["edge"], joinstyle="round", zorder=2))
            if hatch:
                p = Polygon(pts, closed=True, facecolor="none", edgecolor="black", linewidth=self.lw["hatch"], hatch="////" if hatch == "diag" else hatch, zorder=3)
                ax.add_patch(p); plt.rcParams["hatch.linewidth"] = self.lw["hatch"]
        for n, (x, y), (ox, oy) in self.tags:
            ax.plot([x, x + ox], [y, y + oy], color="black", lw=0.4, zorder=5); ax.plot([x], [y], "o", color="black", ms=2, zorder=5)
            ax.add_patch(Circle((x + ox, y + oy), tag_r, facecolor="black", edgecolor="black", zorder=6))
            ax.text(x + ox, y + oy, str(n), color="white", ha="center", va="center", zorder=7, fontproperties=_type("note", True))
        ax.autoscale_view()
        if title: fig.text(0.04, 0.02, title, fontproperties=_type("label"))
        for ext in formats: fig.savefig(f"{base}.{ext}", dpi=dpi)
        plt.close(fig)

if __name__ == "__main__":
    import os
    H, t, YC = 3000, 600, 350; T60 = math.tan(math.radians(60)); HI = H - t / math.cos(math.radians(60))
    xo, xi = (H - YC) / T60, (HI - YC) / T60
    prof = [(-xo, YC), (0, H), (xo, YC), (xi, YC), (0, HI), (-xi, YC)]
    a = Axo("iso"); a.extrude_along(prof, 0, 1500, hatch="diag")
    a.tag(1, (0, 0, H), (200, 500)); a.tag(2, (xo * 0.5, 0, (H + YC) / 2), (700, 300)); a.tag(3, (0, 0, HI - 100), (-500, -300))
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    a.save(os.path.join(out, "axo_demo"), title="J1  SECTIONAL AXONOMETRIC  |  NTS (iso 30)"); print("ok")
