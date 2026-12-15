"""lineweights.py - ONE policy for every line width the skill draws. Widths are always ISO 128-20/-23 series values (mm on paper).

Why a policy and not 'one weight per layer': Ching, Design Drawing (2010) ch.6 "Line weight": line weight is a HIERARCHY that carries depth.
  1. spatial edges (solid meets void: cut profile in plan/section, outer silhouette in axo/iso)  = heaviest
  2. planar corners (interior edges where two faces meet)                                         = intermediate
  3. surface lines (grain, material change, joint lines, hatching)                                = lightest
  plus: elements nearer the viewer / cut plane are heavier, elements farther away are lighter.
The v1 skill drew every member edge on an 'extra-wide' layer (1.0 mm on A2). That removes the hierarchy and the drawing reads as a black mass.

Three adaptive rules (all in code, so a small model gets the same result):
  A. base width follows PAPER SIZE and DRAWING KIND (table BASE).
  B. a line may not exceed ~15% of the paper width of the thing it outlines (cap_for_member): a 60 mm rafter at 1:50 is 1.2 mm on paper, so its edges stay <= 0.18.
  C. in axo/iso/plan each edge gets a depth tier (0 near .. 2 far) and drops one ISO step per tier, never below 0.13.
"""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="lineweights.py", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
from stylekit import STD
SERIES = tuple(STD["lineweights"]["series_mm"])                # ISO 128-20 (ratio 1:sqrt2)
FLOOR = STD["lineweights"]["floor_mm"]

def snap(w):
    return min(SERIES, key=lambda s: abs(s - w))

def step(w, n):
    """move n ISO steps (n<0 thinner). Clamped to [0.13, 2.0]."""
    i = SERIES.index(snap(w)) + n
    return SERIES[max(0, min(len(SERIES) - 1, i))]

# cut / heaviest working line per paper size, loaded from standard.json.
BASE = dict(STD["lineweights"]["base_by_paper"])


def cut_weight_for_thickness(thickness_m, paper="A2"):
    """Cut outline width scaled by real member thickness: min(narrow + 0.6*m, extra_wide), snapped to ISO series."""
    table = STD["lineweights_mm"]
    key = "A0_A1" if paper in ("A0", "A1") else paper
    narrow, _wide, extra_wide = table[key]
    return snap(min(narrow + 0.6 * max(0.0, float(thickness_m)), extra_wide))

def policy(paper="A1", kind="detail"):
    """returns dict semantic class -> width mm.  kind: detail|section|plan|elevation|site|roof|iso|axonometric."""
    c = BASE[paper]
    if kind in ("detail", "section"):
        return dict(cut=c, outline=c, sil=step(c, -2), crease=step(c, -2), beyond=step(c, -3), surface=FLOOR, hatch=FLOOR,
                    hidden=step(c, -3), dim=step(c, -3), leader=step(c, -3), grid=FLOOR, symbol=step(c, -2), frame=0.7, title_outer=0.5, title_inner=0.25)
    if kind in ("plan", "elevation", "site", "roof"):   # cut/ground heavy, visible stepped down by depth
        return dict(cut=c, outline=step(c, -1), sil=step(c, -2), crease=step(c, -3), beyond=step(c, -3), surface=FLOOR, hatch=FLOOR,
                    hidden=step(c, -3), dim=step(c, -3), leader=step(c, -3), grid=FLOOR, symbol=step(c, -2), frame=0.7, title_outer=0.5, title_inner=0.25)
    if kind in ("iso", "axonometric"):   # axo/iso: no cut; silhouette of the whole figure one step under 'cut'
        return dict(cut=c, outline=step(c, -1), sil=step(c, -2), crease=step(c, -3), beyond=FLOOR, surface=FLOOR, hatch=FLOOR,
                    hidden=FLOOR, dim=step(c, -3), leader=step(c, -3), grid=FLOOR, symbol=step(c, -2), frame=0.7, title_outer=0.5, title_inner=0.25)
    raise ValueError(kind)

def cap_for_member(w, member_paper_mm):
    """rule B: line width <= 15% of the member's width on paper, snapped DOWN to the ISO series, floor 0.13."""
    lim = 0.15 * member_paper_mm
    ok = [s for s in SERIES if s <= lim + 1e-9]
    return min(w, ok[-1]) if ok else FLOOR

def tier_of(t):
    """t in 0..1 (1 = nearest viewer) -> depth tier 0 (near) / 1 / 2 (far)."""
    return 0 if t > 0.66 else (1 if t > 0.33 else 2)

def depth_weight(w, t):
    return step(w, -tier_of(t)) if w > FLOOR else FLOOR

def width_for(cls, pol, t=1.0, member_paper_mm=None):
    """full pipeline: class -> base -> depth tier -> member cap."""
    w = pol[cls]
    if cls in ("outline", "sil", "crease"): w = depth_weight(w, t)
    if member_paper_mm is not None and cls in ("outline", "sil", "crease", "cut"): w = cap_for_member(w, member_paper_mm)
    return w

def dxf_lw(w):
    """ezdxf lineweight attribute (1/100 mm)."""
    return int(round(snap(w) * 100))

if __name__ == "__main__":
    for p in BASE:
        print(p, {k: v for k, v in policy(p, "iso").items() if k in ("outline", "sil", "crease", "surface")})
