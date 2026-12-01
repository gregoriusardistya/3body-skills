# Rhino Advanced — BRep Topology, SubD, Booleans & RhinoCommon

## BRep Internal Structure

```
BRep
 +-- Faces (list of trimmed surfaces)
 |    +-- UnderlyingSurface (full untrimmed NURBS surface)
 |    +-- Trim loops (boundary curves)
 +-- Edges (curves shared between faces)
 |    +-- Naked Edge: one adjacent face only (open BRep)
 +-- Vertices (points where edges meet)
 +-- Per-edge tolerances
```

Key validity conditions:
- `brep.IsValid` — faces trim correctly, edges close, no self-intersections
- `brep.IsSolid` — no naked edges (watertight)
- `brep.IsManifold` — no edge shared by more than 2 faces

Pre-flight check before Booleans:
```python
#! python3
import Rhino.Geometry as rg
import scriptcontext as sc

def check_brep_ready(guid):
    """Returns (is_ready, message) for Boolean operations."""
    obj = sc.doc.Objects.Find(guid)
    if obj is None:
        return False, "Object not found"
    brep = obj.Geometry
    if not isinstance(brep, rg.Brep):
        return False, f"Not a BRep — got {type(brep).__name__}"
    if not brep.IsValid:
        return False, "Invalid BRep — run Check or RebuildEdges"
    if not brep.IsSolid:
        naked = sum(1 for e in brep.Edges if e.Valence == rg.EdgeAdjacency.Naked)
        return False, f"Open BRep — {naked} naked edges. Close with Cap or patch."
    return True, "Ready for Boolean"
```

---

## Boolean Operations: Why They Fail

**Symptom:** `BooleanDifference` returns nothing or invalid geometry.

**Five Whys:**
1. Boolean algorithm couldn't compute intersection curves. Why?
2. Intersection is degenerate — surfaces tangent, coplanar, or within tolerance. Why?
3. Cutter sits exactly flush with target face. Why?
4. Design intent was "cut to the face" — but Boolean needs cutter to pass fully through. Why?
5. No guidance to oversize cutters relative to targets.

**Fixes:**
- Extend/scale cutting geometry so it protrudes through all faces
- Check for coplanar faces — offset one by amount > tolerance
- Run `Check` or `SelBadObjects` before Boolean
- Ensure both objects are closed solids
- Try `MergeAllFaces` to simplify over-split faces

```python
#! python3
import Rhino.Geometry as rg
import scriptcontext as sc

def safe_boolean_difference(target_guid, cutter_guid):
    """Boolean difference with pre-flight validation."""
    tol = sc.doc.ModelAbsoluteTolerance
    target = sc.doc.Objects.Find(target_guid).Geometry
    cutter = sc.doc.Objects.Find(cutter_guid).Geometry

    if not isinstance(target, rg.Brep) or not isinstance(cutter, rg.Brep):
        return None, "Both inputs must be BReps"
    if not target.IsSolid:
        return None, "Target is not a closed solid"
    if not cutter.IsSolid:
        return None, "Cutter is not a closed solid"

    results = rg.Brep.CreateBooleanDifference([target], [cutter], tol)
    if not results or len(results) == 0:
        return None, "Boolean failed — check for coplanar/tangent faces"
    return list(results), "Success"
```

---

## SubD Geometry (Rhino 7+)

SubD (Subdivision Surfaces) are smooth surfaces defined by a control cage.

### When to use SubD vs NURBS
| Task | SubD | NURBS/BRep |
|------|------|------------|
| Organic freeform shapes | Yes | Difficult |
| Precise dimensional control | Limited | Yes |
| Complex topology (holes, branching) | Easy | Hard |
| Boolean operations | Convert to BRep first | Native |
| Fabrication-ready output | Convert to BRep or Mesh | Native |

### Key SubD operations in RhinoCommon
```python
#! python3
import Rhino.Geometry as rg
import scriptcontext as sc

# Create SubD from mesh
mesh = sc.doc.Objects.Find(mesh_guid).Geometry
subd = rg.SubD.CreateFromMesh(mesh)

# Convert SubD to BRep for Boolean/fabrication
brep = subd.ToBrep(rg.SubDToBrepOptions.Default)

# Add crease to SubD edge (sharp fold)
# subd.SetEdgeTag(edge_index, rg.SubDEdgeTag.Crease)

# Key commands: SubDFromMesh, ToSubD, SubDCrease, SubDFuse
# QuadRemesh > SubDFromMesh is the standard mesh-to-SubD pipeline
```

---

## Surface Analysis

| Analysis | Command | What to look for |
|----------|---------|-----------------|
| Curvature | `CurvatureAnalysis` | Sharp peaks = G0 joints — problematic for offset |
| Zebra | `Zebra` | Wavy stripes = G1, smooth = G2 continuity |
| Naked edges | `ShowEdges` (naked) | Open BRep edges — must close for Boolean |
| Control points | `PointsOn` | Many control pts = heavy, unstable surface |
| Draft angle | `DraftAngleAnalysis` | Critical for fabrication |

```python
#! python3
import Rhino.Geometry as rg

# Sample surface curvature at UV parameter
surface = brep.Faces[0].UnderlyingSurface()
u_mid = surface.Domain(0).Mid
v_mid = surface.Domain(1).Mid
curvature = surface.CurvatureAt(u_mid, v_mid)
if curvature:
    print(f"Gaussian: {curvature.Gaussian}, Mean: {curvature.Mean}")
```

---

## Architectural Modeling Patterns

### Mass Modeling Workflow
```
1. Profile curves (plans at each floor)    > Loft
2. Loft result (surface or BRep)          > Cap to make solid
3. Subtractive elements (voids, openings) > BooleanDifference
4. Additive elements (balconies, fins)    > BooleanUnion
5. Final mass                             > DupFace for envelope surfaces
```

### Facade Subdivision from Base Surface
```python
#! python3
import Rhino.Geometry as rg
import scriptcontext as sc

def subdivide_surface_grid(srf_guid, u_count, v_count):
    """Creates a UV grid of points on a surface."""
    obj = sc.doc.Objects.Find(srf_guid)
    geom = obj.Geometry

    # Handle both Surface and Brep input
    if isinstance(geom, rg.Brep):
        surface = geom.Faces[0].UnderlyingSurface()
    elif isinstance(geom, rg.Surface):
        surface = geom
    else:
        print(f"Expected Surface or Brep, got {type(geom).__name__}")
        return None

    u_dom = surface.Domain(0)
    v_dom = surface.Domain(1)
    tol = sc.doc.ModelAbsoluteTolerance

    points = []
    for i in range(u_count + 1):
        u = u_dom.ParameterAt(i / u_count)
        row = []
        for j in range(v_count + 1):
            v = v_dom.ParameterAt(j / v_count)
            pt = surface.PointAt(u, v)
            row.append(pt)
        points.append(row)

    # Add points to document on a working layer
    import rhinoscriptsyntax as rs
    layer = "Facade_Grid"
    if not rs.IsLayer(layer):
        rs.AddLayer(layer, (200, 100, 50))

    for row in points:
        for pt in row:
            sc.doc.Objects.AddPoint(pt)
    sc.doc.Views.Redraw()
    return points
```

---

## RhinoCommon Key Namespaces

| Namespace | Contains |
|-----------|----------|
| `Rhino.Geometry` | Point3d, Curve, Surface, Brep, Mesh, SubD, Transform, Vector3d, Plane |
| `Rhino.DocObjects` | RhinoObject, ObjectAttributes, Layer |
| `Rhino.Commands` | Command base class, Result enum |
| `Rhino.Input` | GetObject, GetPoint, GetNumber — user interaction |
| `scriptcontext` | `sc.doc` = active document; `sc.escape_test()` = check Escape key |

### Common RhinoCommon operations
```python
#! python3
import Rhino.Geometry as rg
import scriptcontext as sc

tol = sc.doc.ModelAbsoluteTolerance

# Move
xform = rg.Transform.Translation(rg.Vector3d(5, 0, 0))
brep.Transform(xform)

# Offset surface (note: returns tuple, not single Brep)
offsets, outblends = rg.Brep.CreateOffsetBrep(brep, 0.2, True, True, tol)

# Create plane
plane = rg.Plane(rg.Point3d(0, 0, 0), rg.Vector3d.ZAxis)

# Intersect two BReps
success, curves, pts = rg.Intersect.Intersection.BrepBrep(brep_a, brep_b, tol)

# IMPORTANT: Vector3d.Unitize() returns bool, modifies in place
vec = rg.Vector3d(3, 4, 0)
vec.Unitize()  # vec is now (0.6, 0.8, 0) — do NOT assign return value
```

---

## Non-Destructive Scripting

Always protect original geometry:
```python
#! python3
import rhinoscriptsyntax as rs
import time

def create_working_layer(base_name):
    """Creates a timestamped layer for script output."""
    layer_name = f"AI_{base_name}_{int(time.time())}"
    rs.AddLayer(layer_name, (0, 150, 255))
    return layer_name
```
