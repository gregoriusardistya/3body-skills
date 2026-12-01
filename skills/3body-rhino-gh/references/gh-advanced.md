# Grasshopper Advanced — Data Trees, Scripting & Optimization

## Data Trees: The Full Picture

A data tree is a hierarchical structure with data in **branches** addressed by **paths**.

```
{0;0} > [Point, Point, Point]
{0;1} > [Point, Point, Point]
{1;0} > [Point, Point, Point]
```

**Why trees exist:** One-to-many operations (dividing 4 curves into 10 points) produce structure: 4 branches, 10 items each. Without trees, you lose which points belong to which curve.

---

## Tree Operations: The 5 You Must Know

### 1. Flatten
Collapses all branches into one list. Path structure lost.
```
Before: {0;0}: [A,B,C]  {0;1}: [D,E,F]
After:  {0}: [A,B,C,D,E,F]
```
Use when: treating all items as one collection.

### 2. Graft
Each item gets its own branch.
```
Before: {0}: [A,B,C]
After:  {0;0}: [A]  {0;1}: [B]  {0;2}: [C]
```
Use when: one-to-one matching between trees of different depth.

### 3. Simplify
Removes shared path prefixes (housekeeping).

### 4. Path Mapper
Rewrites tree paths by formula. Most powerful tree tool.
Use when: reorganizing branch membership (e.g., transpose row-major to column-major).

### 5. Flip Matrix
Transposes 2D tree: rows become columns.
Use when: built a grid row-by-row but need column-by-column processing.

---

## Matching Rules

When inputs have different structures, GH uses matching:
- **Shortest list**: stops at shortest input (default, safest)
- **Longest list**: repeats last item of shorter inputs
- **Cross-reference**: Cartesian product (can explode data — use carefully)

Right-click an input > `Flatten`, `Graft`, `Simplify` directly on the wire.

---

## Diagnosing Data Tree Problems

| Symptom | Cause | Fix |
|---------|-------|-----|
| "Data conversion failed" | Type mismatch on wire | Insert conversion component |
| "Item index out of range" | List access beyond length | Use Panel to check list size |
| Geometry looks scrambled | Tree structure mismatch | Use Param Viewer to compare trees |
| Definition very slow | Cross-referenced data explosion | Switch to Shortest/Longest matching |

```
Debugging checklist:
1. Panel on every suspicious output — see actual data
2. Param Viewer on key wires — see tree structure
3. Right-click red/orange components — read error message
4. Disable components upstream to isolate where data breaks
```

---

## GHPython: Custom Logic

### Rhino 8 — Python 3 Script Component (default)

```python
"""Move points by their index * height"""
import Rhino.Geometry as rg

# inputs: pts (Point3d, List), height (Number, Item)
# outputs: moved_pts

if pts is None or height is None:
    moved_pts = None
else:
    moved_pts = [pt + rg.Vector3d(0, 0, i * height) for i, pt in enumerate(pts)]
```

### Component Setup (critical)

1. Double-click canvas > "Python 3 Script" (Rhino 8) or "GHPython" (Rhino 7)
2. Right-click each input > rename to match variable names
3. Right-click each input > set `Type hint` (Point3d, Number, Brep, etc.)
4. Right-click each input > set `Access`: Item / List / Tree
5. Outputs: assign to variable matching output name

### Accessing RhinoCommon from GHPython

```python
import Rhino.Geometry as rg
import scriptcontext as sc

if isinstance(x, rg.Brep):
    area_mass = rg.AreaMassProperties.Compute(x)
    if area_mass:
        area = area_mass.Area
        centroid = area_mass.Centroid
```

### Null Safety Pattern

```python
import Grasshopper.Kernel as ghk

if brep is None:
    area = None
    ghenv.Component.AddRuntimeMessage(
        ghk.GH_RuntimeMessageLevel.Warning,
        "Input brep is null — check upstream"
    )
else:
    props = rg.AreaMassProperties.Compute(brep)
    area = props.Area if props else None
```

### Baking from GHPython

```python
import scriptcontext as sc
import Rhino

# Switch to Rhino document context
sc.doc = Rhino.RhinoDoc.ActiveDoc
sc.doc.Objects.AddBrep(brep)
sc.doc.Views.Redraw()
# Switch back to GH document
sc.doc = ghdoc
```

---

## C# Script Components

Full GH SDK access, faster than Python for heavy operations.

```csharp
using Rhino.Geometry;
using Grasshopper.Kernel.Data;
using Grasshopper.Kernel.Types;
using System.Collections.Generic;

private void RunScript(List<Curve> curves, int count, ref object points)
{
    var tree = new GH_Structure<GH_Point>();
    if (curves == null) { points = tree; return; }

    for (int i = 0; i < curves.Count; i++)
    {
        var path = new GH_Path(i);
        if (curves[i] == null) continue;
        double[] ts = curves[i].DivideByCount(count, true);
        if (ts == null) continue;
        foreach (double t in ts)
            tree.Append(new GH_Point(curves[i].PointAt(t)), path);
    }
    points = tree;
}
```

Use C# when:
- Maximum performance needed (10k+ objects)
- Full `Grasshopper.Kernel` SDK access (custom params, tree manipulation)
- Robust exception handling needed

---

## Custom GH Component (Full SDK, for plugins)

```csharp
public class MyComponent : GH_Component
{
    public MyComponent()
        : base("My Component", "MyCmp", "Does something", "Custom", "Tools") {}

    protected override void RegisterInputParams(GH_InputParamManager pManager)
    {
        pManager.AddCurveParameter("Curves", "C", "Input curves", GH_ParamAccess.list);
        pManager.AddIntegerParameter("Count", "N", "Division count", GH_ParamAccess.item, 10);
    }

    protected override void RegisterOutputParams(GH_OutputParamManager pManager)
    {
        pManager.AddPointParameter("Points", "P", "Division points", GH_ParamAccess.tree);
    }

    protected override void SolveInstance(IGH_DataAccess DA)
    {
        var curves = new List<Curve>();
        int n = 10;
        if (!DA.GetDataList(0, curves)) return;
        DA.GetData(1, ref n);

        var tree = new GH_Structure<GH_Point>();
        for (int i = 0; i < curves.Count; i++)
        {
            var path = new GH_Path(i);
            double[] ts = curves[i].DivideByCount(n, true);
            if (ts == null) continue;
            foreach (double t in ts)
                tree.Append(new GH_Point(curves[i].PointAt(t)), path);
        }
        DA.SetDataTree(0, tree);
    }

    public override Guid ComponentGuid => new Guid("YOUR-GUID-HERE");
}
```

---

## Optimization with Galapagos

Setup:
1. Sliders drive geometry parameters
2. Component outputs single fitness number (area, distance, cost)
3. Add **Galapagos**: connect sliders to `Genome`, fitness to `Fitness`
4. Double-click Galapagos > Start

Limitations:
- Single-objective only (use **Octopus** for multi-objective)
- Can get stuck in local optima — run multiple times
- Fitness must be a single number, not a list

---

## Key Plugin Ecosystem

| Plugin | Use case |
|--------|---------|
| **Weaverbird** | Subdivision meshes, mesh operations |
| **Kangaroo 2** | Physics simulation, form-finding, mesh relaxation |
| **Galapagos** | Evolutionary optimization (built-in) |
| **Octopus** | Multi-objective optimization |
| **Ladybug Tools** | Environmental analysis, solar, wind |
| **Karamba3D** | Structural analysis |
| **LunchBox** | Panelization, geometry patterns |
| **Human** | Enhanced UI, geometry baking |
| **Pufferfish** | Advanced morphing, tweening |
| **Hops** | Remote solver, compute offloading |
| **Speckle** | BIM interop, model sharing |

Always check Rhino version compatibility before installing plugins.
