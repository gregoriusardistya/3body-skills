# Grasshopper Tool Schema — Code Generation Reference

Code for GHPython and C# Script components. All code is paste-ready.
Default target: **Rhino 8 / Python 3 Script component**. Rhino 7 differences noted.

---

## GHPython Component Setup Checklist

1. Add a **Python 3 Script** component (Rhino 8) or **GHPython** (Rhino 7)
2. Right-click each input > **rename** to match variable names
3. Right-click each input > set **Type hint** (Point3d, Curve, Brep, Number, etc.)
4. Right-click each input > set **Access**: Item / List / Tree
5. Outputs: assign values to named output variables

---

## Tool: Divide Curve and Get Points

```
Where to run: GHPython component
Inputs: crv (Curve, Item), count (Integer, Item)
Outputs: pts (Point3d list), tangents (Vector3d list), params (Number list)
```

```python
import Rhino.Geometry as rg

if crv is None or count is None or count < 2:
    pts = tangents = params = None
else:
    t_params = crv.DivideByCount(int(count), True)
    if t_params is None:
        pts = tangents = params = []
    else:
        pts = [crv.PointAt(t) for t in t_params]
        tangents = [crv.TangentAt(t) for t in t_params]
        params = list(t_params)
```

---

## Tool: Move Points by Vector

```
Where to run: GHPython component
Inputs: pts (Point3d, List), vec (Vector3d, Item)
Outputs: moved_pts
```

```python
import Rhino.Geometry as rg

if pts is None or vec is None:
    moved_pts = None
else:
    moved_pts = [pt + vec for pt in pts]
```

---

## Tool: Surface UV Division

```
Where to run: GHPython component
Inputs: srf (Surface or Brep, Item), u_count (Integer, Item), v_count (Integer, Item)
Outputs: pts, normals
```

```python
import Rhino.Geometry as rg

if srf is None:
    pts = normals = None
else:
    # Extract underlying surface from Brep or Surface
    if isinstance(srf, rg.Brep):
        if srf.Faces.Count == 0:
            pts = normals = None
        else:
            surface = srf.Faces[0].UnderlyingSurface()
            if srf.Faces.Count > 1:
                ghenv.Component.AddRuntimeMessage(
                    Grasshopper.Kernel.GH_RuntimeMessageLevel.Warning,
                    f"Brep has {srf.Faces.Count} faces — using first face only"
                )
    elif isinstance(srf, rg.Surface):
        surface = srf
    else:
        ghenv.Component.AddRuntimeMessage(
            Grasshopper.Kernel.GH_RuntimeMessageLevel.Error,
            f"Expected Surface or Brep, got {type(srf).__name__}"
        )
        pts = normals = None
        surface = None

    if surface is not None:
        u_dom = surface.Domain(0)
        v_dom = surface.Domain(1)
        u_n = max(2, int(u_count))
        v_n = max(2, int(v_count))

        pts = []
        normals = []
        for i in range(u_n):
            u = u_dom.ParameterAt(i / (u_n - 1))
            for j in range(v_n):
                v = v_dom.ParameterAt(j / (v_n - 1))
                pts.append(surface.PointAt(u, v))
                normals.append(surface.NormalAt(u, v))
```

---

## Tool: Create Panels from Surface Grid

```
Where to run: GHPython component
Inputs: srf (Brep or Surface, Item), u_count (Integer, Item), v_count (Integer, Item)
Outputs: panels (Brep list), centers (Point3d list)
```

```python
import Rhino
import Rhino.Geometry as rg

if srf is None:
    panels = centers = None
else:
    # Get the surface to subdivide
    if isinstance(srf, rg.Brep):
        if srf.Faces.Count == 0:
            panels = centers = None
            raise Exception("Empty Brep")
        surface = srf.Faces[0].UnderlyingSurface()
    elif isinstance(srf, rg.Surface):
        surface = srf
    else:
        panels = centers = None
        raise Exception(f"Expected Surface or Brep, got {type(srf).__name__}")

    u_dom = surface.Domain(0)
    v_dom = surface.Domain(1)
    u_n = max(1, int(u_count))
    v_n = max(1, int(v_count))
    tol = Rhino.RhinoDoc.ActiveDoc.ModelAbsoluteTolerance

    panels = []
    centers = []

    for i in range(u_n):
        u0 = u_dom.ParameterAt(i / u_n)
        u1 = u_dom.ParameterAt((i + 1) / u_n)
        for j in range(v_n):
            v0 = v_dom.ParameterAt(j / v_n)
            v1 = v_dom.ParameterAt((j + 1) / v_n)

            # Get corner points and create panel from them
            p00 = surface.PointAt(u0, v0)
            p10 = surface.PointAt(u1, v0)
            p11 = surface.PointAt(u1, v1)
            p01 = surface.PointAt(u0, v1)

            # Create panel as a Brep from corner points
            corners = [p00, p10, p11, p01]
            panel_srf = rg.NurbsSurface.CreateFromCorners(p00, p10, p11, p01)
            if panel_srf:
                panel_brep = panel_srf.ToBrep()
                if panel_brep and panel_brep.IsValid:
                    panels.append(panel_brep)
                    mp = rg.AreaMassProperties.Compute(panel_brep)
                    if mp:
                        centers.append(mp.Centroid)
```

---

## Tool: Loft from Curves

```
Where to run: GHPython component
Inputs: curves (Curve, List), closed (Boolean, Item), loft_type (Integer, Item: 0=Normal, 1=Loose, 2=Tight, 3=Straight)
Outputs: loft_brep
```

```python
import Rhino.Geometry as rg

loft_type_map = {
    0: rg.LoftType.Normal,
    1: rg.LoftType.Loose,
    2: rg.LoftType.Tight,
    3: rg.LoftType.Straight,
}

if curves is None or len(curves) < 2:
    loft_brep = None
    ghenv.Component.AddRuntimeMessage(
        Grasshopper.Kernel.GH_RuntimeMessageLevel.Warning,
        "Need at least 2 curves to loft"
    )
else:
    lt = int(loft_type) if loft_type is not None else 0
    ltype = loft_type_map.get(lt, rg.LoftType.Normal)
    results = rg.Brep.CreateFromLoft(
        curves, rg.Point3d.Unset, rg.Point3d.Unset,
        ltype, bool(closed) if closed is not None else False
    )
    loft_brep = results[0] if results else None
    if not loft_brep:
        ghenv.Component.AddRuntimeMessage(
            Grasshopper.Kernel.GH_RuntimeMessageLevel.Error,
            "Loft failed — check curve directions and ordering"
        )
```

---

## Tool: Safe Area Computation

```
Where to run: GHPython component
Inputs: geo (Brep or Surface or Mesh, List)
Outputs: areas (Number list)
```

```python
import Rhino.Geometry as rg

if geo is None:
    areas = None
else:
    areas = []
    for g in geo:
        if g is None:
            areas.append(None)
        elif isinstance(g, (rg.Brep, rg.Surface)):
            props = rg.AreaMassProperties.Compute(g)
            areas.append(props.Area if props else None)
        elif isinstance(g, rg.Mesh):
            # Mesh area via AreaMassProperties — NOT mesh.Area()
            props = rg.AreaMassProperties.Compute(g)
            areas.append(props.Area if props else None)
        else:
            areas.append(None)
```

---

## C# Script Component — Divide Curves into Tree

```
Where to run: C# Script component
Inputs: curves (List<Curve>), count (int)
Outputs: points (DataTree<Point3d>)
```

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

---

## Rhino 7 vs 8 GHPython Differences

| Feature | Rhino 7 (IronPython 2.7) | Rhino 8 (CPython 3) |
|---------|--------------------------|---------------------|
| Component name | "GHPython" | "Python 3 Script" |
| String format | `"{}".format(x)` | `f"{x}"` |
| Print | `print x` or `print(x)` | `print(x)` only |
| Division | `5/2 = 2` (int) | `5/2 = 2.5` (float) |
| External packages | None | pip via `# r: package` |
| `ghenv` access | Direct | Same API |
| RuntimeMessage | `ghenv.Component.AddRuntimeMessage(...)` | Same, but import `Grasshopper.Kernel` explicitly in complex cases |
| Type checking | `isinstance()` works | Same |
