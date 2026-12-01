# Panelization Pattern

## Intent

**Design goal:** Subdivide a surface into discrete panels for fabrication, visualization,
or structural analysis. Each panel is a flat or near-flat element mapped to the host surface.

**Architectural uses:**
- Curtain wall facade panels
- Cladding systems on freeform surfaces
- Solar panel layout optimization
- Acoustic ceiling tile distribution

---

## Grasshopper Approach (Built-in Components)

```
[Surface] > [Isotrim + Divide Domain²] > Panel surfaces
                                              |
                                              v
                                    [Area] > panel areas
                                    [Deconstruct Brep] > edges for fabrication
```

Key components:
- `Divide Domain²` (Maths > Domain) > creates UV sub-domains
- `Isotrim` (Surface > Util) > extracts surface patches from sub-domains
- `Area` (Surface > Analysis) > computes panel areas
- `List Item` > access individual panels

---

## GHPython: UV Panelization

```
Where to run: GHPython component
Inputs: srf (Surface or Brep, Item), u_count (Integer, Item), v_count (Integer, Item)
Outputs: panels (Brep list), centers (Point3d list), areas (Number list)
```

```python
import Rhino
import Rhino.Geometry as rg

if srf is None:
    panels = centers = areas = None
else:
    # Extract surface
    if isinstance(srf, rg.Brep):
        surface = srf.Faces[0].UnderlyingSurface()
    elif isinstance(srf, rg.Surface):
        surface = srf
    else:
        panels = centers = areas = None
        raise Exception(f"Expected Surface or Brep, got {type(srf).__name__}")

    u_dom = surface.Domain(0)
    v_dom = surface.Domain(1)
    u_n = max(1, int(u_count))
    v_n = max(1, int(v_count))

    panels = []
    centers = []
    areas = []

    for i in range(u_n):
        u0 = u_dom.ParameterAt(i / u_n)
        u1 = u_dom.ParameterAt((i + 1) / u_n)
        for j in range(v_n):
            v0 = v_dom.ParameterAt(j / v_n)
            v1 = v_dom.ParameterAt((j + 1) / v_n)

            # Create panel from four corner points
            p00 = surface.PointAt(u0, v0)
            p10 = surface.PointAt(u1, v0)
            p11 = surface.PointAt(u1, v1)
            p01 = surface.PointAt(u0, v1)

            panel_srf = rg.NurbsSurface.CreateFromCorners(p00, p10, p11, p01)
            if panel_srf:
                panel_brep = panel_srf.ToBrep()
                if panel_brep and panel_brep.IsValid:
                    panels.append(panel_brep)
                    mp = rg.AreaMassProperties.Compute(panel_brep)
                    if mp:
                        centers.append(mp.Centroid)
                        areas.append(mp.Area)
```

---

## Planarity Check for Fabrication

Flat panels are cheaper to fabricate. Check panel planarity:

```python
import Rhino.Geometry as rg

# inputs: panels (Brep, List)
# outputs: planar_flags (Boolean list), deviations (Number list)

if panels is None:
    planar_flags = deviations = None
else:
    tol = Rhino.RhinoDoc.ActiveDoc.ModelAbsoluteTolerance
    planar_flags = []
    deviations = []
    for panel in panels:
        if panel is None:
            planar_flags.append(False)
            deviations.append(None)
            continue
        # Get corner points
        verts = [v.Location for v in panel.Vertices]
        if len(verts) < 4:
            planar_flags.append(True)
            deviations.append(0.0)
            continue
        # Fit a plane to the vertices
        ok, plane = rg.Plane.FitPlaneToPoints(verts)
        if ok == rg.PlaneFitResult.Success:
            max_dev = max(abs(plane.DistanceTo(v)) for v in verts)
            planar_flags.append(max_dev < tol * 10)
            deviations.append(max_dev)
        else:
            planar_flags.append(False)
            deviations.append(None)
```

---

## Hexagonal Panelization

```python
import Rhino.Geometry as rg
import math

# inputs: srf (Surface, Item), size (Number, Item), rows (Integer, Item)
# outputs: hex_panels (Polyline list)

if srf is None:
    hex_panels = None
else:
    if isinstance(srf, rg.Brep):
        surface = srf.Faces[0].UnderlyingSurface()
    else:
        surface = srf

    u_dom = surface.Domain(0)
    v_dom = surface.Domain(1)
    s = float(size) if size else 1.0
    n_rows = max(2, int(rows))

    # Hex grid spacing
    dx = s * 1.5
    dy = s * math.sqrt(3)

    hex_panels = []
    row = 0
    v_step = 1.0 / n_rows

    for i in range(n_rows):
        v_base = v_dom.ParameterAt(i * v_step)
        n_cols = int(u_dom.Length / dx) + 1
        for j in range(n_cols):
            u_base = u_dom.ParameterAt(j / n_cols)
            center = surface.PointAt(u_base, v_base)
            normal = surface.NormalAt(u_base, v_base)
            normal.Unitize()

            # Create hex on the surface tangent plane
            plane = rg.Plane(center, normal)
            hex_pts = []
            for k in range(6):
                angle = math.pi / 3 * k + math.pi / 6
                dx_pt = s * math.cos(angle)
                dy_pt = s * math.sin(angle)
                hex_pts.append(plane.PointAt(dx_pt, dy_pt))
            hex_pts.append(hex_pts[0])  # close
            hex_panels.append(rg.Polyline(hex_pts))
```
