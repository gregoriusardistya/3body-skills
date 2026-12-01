# Rhino Foundations

## The Rhino Document Model

Everything in Rhino lives inside a **RhinoDoc** — a container for geometry, layers, views, and settings. Each object has:
- A **GUID** (unique ID)
- A **geometry type** (curve, surface, BRep, mesh, SubD, etc.)
- **Attributes** (layer, color, name, render material)
- A **bounding box** in 3D space

Scripting always means: find objects in the doc > read or modify their geometry > update the doc.

---

## Geometry Types

### Point / Point Cloud
- `Point3d(x, y, z)` in RhinoCommon.
- Used as: reference markers, attractor points, grid nodes, sampling locations.

### Curve
- Any 1D shape: line, arc, circle, polyline, NURBS curve, ellipse.
- Starting material for most surface operations (loft, sweep, extrude).
- Key property: **degree** — higher degree = smoother but heavier.
- In RhinoCommon: `Curve` is the base class; `NurbsCurve`, `LineCurve`, `ArcCurve`, `PolylineCurve` are subtypes.

### Surface
- A 2D shape in 3D space with UV parameter space.
- Always open (has edges, not closed into a solid).
- Key properties: **degree U/V**, **control point grid**, **knot vectors**.
- Created from: loft, sweep, revolve, extrude, patch.

### BRep (Boundary Representation)
- Collection of **trimmed surfaces** joined at edges.
- Can be open (shell) or closed (solid — watertight, has volume).
- Used for: all solid modeling, Booleans, rooms/masses, detailed building components.
- Key checks: `brep.IsValid`, `brep.IsSolid` — Booleans require closed, valid BReps.

### SubD (Subdivision Surface) — Rhino 7+
- Smooth subdivision surface for organic/freeform modeling.
- Edit via control cage (low-poly), display as smooth surface.
- Convert to BRep: `subd.ToBrep()` or to Mesh: `subd.ToMesh(displayDensity)`.
- Key commands: `SubDFromMesh`, `SubDCrease`, `SubDFuse`, `QuadRemesh` (mesh > SubD pipeline).
- Advantage over NURBS: easier to edit complex topology, always smooth.

### Mesh
- Collection of flat polygonal faces (triangles + quads). No UV parameters.
- Lighter to render than BReps, but geometry is approximated (faceted).
- Used for: rendering, structural analysis, 3D printing, large-scale terrain.
- Key checks: `mesh.IsValid`, `mesh.IsClosed`.
- Area: use `AreaMassProperties.Compute(mesh).Area` — NOT `mesh.Area()`.

### Extrusion
- Lightweight BRep for simple straight extrusions (walls, columns).
- Faster than full BRep — Rhino uses it automatically for simple shapes.

---

## BRep vs Mesh vs SubD: When to Use Which

| Situation | Use |
|-----------|-----|
| Precise modeling, Booleans, fabrication drawings | BRep |
| Rendering, large datasets, analysis, 3D printing | Mesh |
| Organic/freeform shapes, easy topology editing | SubD |
| Panelization output to fabrication | Convert BRep > Mesh at output stage |
| Structural analysis (Karamba, etc.) | Mesh |
| Early-stage massing in GH | BRep (easier to modify) |
| Real-time visualization of complex geometry | Mesh |

BReps are **exact** (NURBS), Meshes are **approximate** (polygons), SubD is **smooth** (limit surface). A BRep can be converted to Mesh; you cannot recover a BRep from a Mesh without re-modeling. SubD converts cleanly to both.

---

## Working with Layers

Layers are the organizational backbone. Every object lives on a layer.
- Name layers by **function**: `Structure`, `Envelope`, `Context`, `AI_work`
- Lock layers before scripting to protect existing geometry
- Use `rs.AddLayer()` to ensure a layer exists before adding objects

---

## Key Rhino Commands (80/20 Rule)

| Command | What it does |
|---------|-------------|
| `Loft` | Surface through a series of curves |
| `Sweep1` / `Sweep2` | Profile along one or two rail curves |
| `Revolve` | Rotates profile around an axis |
| `ExtrudeCrv` | Extrudes a curve in a direction |
| `BooleanUnion` / `BooleanDifference` | Merge or subtract closed solids |
| `OffsetSrf` | Offsets a surface by distance |
| `FilletEdge` | Rounds sharp BRep edges |
| `DupEdge` / `DupFace` | Extracts curves/surfaces from BReps |
| `Contour` | Section curves through geometry |
| `Divide` | Divides curve into equal segments |
| `Project` | Projects curves onto surfaces |
| `FlowAlongSrf` | Morphs geometry from flat to target surface |
| `QuadRemesh` | Creates clean quad mesh from any geometry |
| `SubDFromMesh` | Converts mesh to SubD |
| `Check` / `SelBadObjects` | Validates geometry |
| `Properties` | Inspect object type, layer, area, volume |

---

## Basic Scripting

Rhino Python editor: `Tools > PythonScript > Edit` (Rhino 7) or `ScriptEditor` command (Rhino 8).

### rhinoscriptsyntax (beginner-friendly)

```python
import rhinoscriptsyntax as rs

# Create a box
corners = rs.AddBox([
    (0,0,0), (10,0,0), (10,10,0), (0,10,0),
    (0,0,5), (10,0,5), (10,10,5), (0,10,5)
])

# Move it
rs.MoveObject(corners, (5, 0, 0))

# Get area
srf_id = rs.GetObject("Pick a surface", rs.filter.surface)
if srf_id:
    area = rs.SurfaceArea(srf_id)
    print("Area: {}".format(area[0]))
```

### Common Script Pattern

```python
import rhinoscriptsyntax as rs

# 1. Get input
obj_id = rs.GetObject("Select geometry", rs.filter.surface)
if obj_id:
    # 2. Ensure output layer exists
    target_layer = "AI_work"
    if not rs.IsLayer(target_layer):
        rs.AddLayer(target_layer)

    # 3. Place result on the layer
    rs.ObjectLayer(obj_id, target_layer)
    print("Done.")
```

---

## Units and Tolerances

Always check document units before modeling. Mismatched units cause Boolean failures.

- Access: `File > Document Properties > Units`
- Absolute tolerance: minimum distance for edges to be considered coincident. Default: 0.01mm.
- Rule: geometry should be larger than 100x the tolerance.

In scripts — always use document tolerance, never hardcode:
```python
import scriptcontext as sc
tol = sc.doc.ModelAbsoluteTolerance
```
