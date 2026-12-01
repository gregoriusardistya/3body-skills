# Rhino Tool Schema — Code Generation Reference

When generating Rhino Python code, use this as canonical reference.
All code targets **Rhino 8 / CPython 3** by default. Note Rhino 7 differences where relevant.

---

## Where Code Runs

| Environment | Access | Best for |
|-------------|--------|----------|
| **Rhino 8 Script Editor** | `ScriptEditor` command | Modern CPython 3, pip packages, debugging |
| **Rhino Python Editor** | `Tools > PythonScript > Edit` | Legacy IronPython 2.7 (Rhino 7) |
| **GHPython component** | Double-click canvas > "Python 3 Script" | Logic inside GH definitions |

---

## Core Import Block

```python
#! python3
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc

# Always use document tolerance — never hardcode
tol = sc.doc.ModelAbsoluteTolerance
ang_tol = sc.doc.ModelAngleToleranceRadians
```

For rhinoscriptsyntax (beginner-friendly):
```python
#! python3
import rhinoscriptsyntax as rs
```

---

## Tool: get_doc_state

```python
#! python3
# Where to run: Rhino Script Editor
# Output: prints doc summary, returns dict

import Rhino
import scriptcontext as sc

def get_doc_state():
    doc = sc.doc
    objects = []
    for obj in doc.Objects:
        if not obj.IsValid:
            continue
        bbox = obj.Geometry.GetBoundingBox(True)
        objects.append({
            "id": str(obj.Id),
            "type": obj.Geometry.GetType().Name,
            "layer": doc.Layers[obj.Attributes.LayerIndex].FullPath,
            "bbox_min": [bbox.Min.X, bbox.Min.Y, bbox.Min.Z],
            "bbox_max": [bbox.Max.X, bbox.Max.Y, bbox.Max.Z],
        })
    return {
        "objects": objects,
        "object_count": len(objects),
        "units": str(doc.ModelUnitSystem),
        "tolerance": doc.ModelAbsoluteTolerance,
        "layer_count": doc.Layers.ActiveCount,
    }

state = get_doc_state()
print(f"Document: {state['object_count']} objects, {state['units']}, tol={state['tolerance']}")
```

---

## Tool: create_geometry

### Box
```python
#! python3
# Where to run: Rhino Script Editor or GHPython
# Inputs: width, depth, height, origin
# Output: BRep added to document

import Rhino.Geometry as rg
import scriptcontext as sc

def create_box(width, depth, height, origin=(0, 0, 0)):
    base_plane = rg.Plane(rg.Point3d(*origin), rg.Vector3d.ZAxis)
    box = rg.Box(base_plane, rg.Interval(0, width), rg.Interval(0, depth), rg.Interval(0, height))
    brep = box.ToBrep()
    if brep and brep.IsValid:
        sc.doc.Objects.AddBrep(brep)
        sc.doc.Views.Redraw()
        return brep
    return None
```

### Loft Surface from Curves
```python
#! python3
# Where to run: Rhino Script Editor
# Inputs: selected curves in order
# Output: Lofted BRep

import rhinoscriptsyntax as rs
import Rhino.Geometry as rg
import scriptcontext as sc

curve_ids = rs.GetObjects("Select curves in order", rs.filter.curve)
if curve_ids and len(curve_ids) >= 2:
    curves = [sc.doc.Objects.Find(cid).Geometry for cid in curve_ids]
    breps = rg.Brep.CreateFromLoft(
        curves, rg.Point3d.Unset, rg.Point3d.Unset,
        rg.LoftType.Normal, False
    )
    if breps:
        for b in breps:
            sc.doc.Objects.AddBrep(b)
        sc.doc.Views.Redraw()
        print(f"Loft created: {len(breps)} BRep(s)")
    else:
        print("Loft failed — check curve directions and ordering")
```

### Extrusion from Closed Curve
```python
#! python3
# Where to run: Rhino Script Editor
# Inputs: closed planar curve, height
# Output: Capped solid extrusion

import rhinoscriptsyntax as rs
import Rhino.Geometry as rg
import scriptcontext as sc

crv_id = rs.GetObject("Select closed planar curve", rs.filter.curve)
if crv_id:
    crv = sc.doc.Objects.Find(crv_id).Geometry
    if not crv.IsClosed:
        print("Error: curve must be closed")
    elif not crv.IsPlanar():
        print("Error: curve must be planar")
    else:
        height = 4.0
        extrusion = rg.Extrusion.Create(crv, height, True)  # True = cap
        if extrusion and extrusion.IsValid:
            sc.doc.Objects.AddExtrusion(extrusion)
            sc.doc.Views.Redraw()
            print("Extrusion created")
        else:
            print("Extrusion failed — check curve validity")
```

---

## Tool: transform_object

```python
#! python3
# Where to run: Rhino Script Editor or GHPython
import Rhino.Geometry as rg
import scriptcontext as sc
import math

def move_object(obj_id, dx, dy, dz):
    xform = rg.Transform.Translation(dx, dy, dz)
    sc.doc.Objects.Transform(obj_id, xform, True)
    sc.doc.Views.Redraw()

def rotate_object(obj_id, axis_origin, axis_dir, angle_degrees):
    axis = rg.Vector3d(*axis_dir)
    pt = rg.Point3d(*axis_origin)
    xform = rg.Transform.Rotation(math.radians(angle_degrees), axis, pt)
    sc.doc.Objects.Transform(obj_id, xform, True)
    sc.doc.Views.Redraw()

def array_linear(obj_id, direction, count, spacing):
    """Creates a linear array. Returns list of GUIDs."""
    dir_vec = rg.Vector3d(*direction)
    dir_vec.Unitize()  # returns bool, modifies dir_vec in place
    results = [obj_id]
    for i in range(1, count):
        xform = rg.Transform.Translation(dir_vec * spacing * i)
        new_id = sc.doc.Objects.Transform(obj_id, xform, False)  # False = copy
        results.append(new_id)
    sc.doc.Views.Redraw()
    return results
```

---

## Tool: modify_geometry (Boolean)

```python
#! python3
# Where to run: Rhino Script Editor
# Inputs: target and cutter BRep GUIDs
# Output: Boolean result replaces originals

import Rhino.Geometry as rg
import scriptcontext as sc

def boolean_difference(target_id, cutter_id):
    tol = sc.doc.ModelAbsoluteTolerance
    target_obj = sc.doc.Objects.Find(target_id)
    cutter_obj = sc.doc.Objects.Find(cutter_id)

    if target_obj is None or cutter_obj is None:
        print("Error: object not found")
        return None

    target = target_obj.Geometry
    cutter = cutter_obj.Geometry

    # Pre-flight
    if not isinstance(target, rg.Brep) or not isinstance(cutter, rg.Brep):
        print("Error: both inputs must be BReps")
        return None
    if not target.IsSolid:
        print("Warning: target is not a closed solid")
    if not cutter.IsSolid:
        print("Warning: cutter is not a closed solid")

    results = rg.Brep.CreateBooleanDifference([target], [cutter], tol)
    if not results or len(results) == 0:
        print("Boolean failed — check for coplanar/tangent faces, or extend cutter")
        return None

    sc.doc.Objects.Delete(target_obj, True)
    sc.doc.Objects.Delete(cutter_obj, True)
    added = []
    for r in results:
        guid = sc.doc.Objects.AddBrep(r)
        added.append(guid)
    sc.doc.Views.Redraw()
    print(f"Boolean difference: {len(results)} result(s)")
    return added
```

---

## Tool: query_object

```python
#! python3
# Where to run: Rhino Script Editor
# Inputs: object GUID, list of analyses
# Output: dict of requested properties

import Rhino.Geometry as rg
import scriptcontext as sc

def query_object(obj_id, analyses=None):
    if analyses is None:
        analyses = ["type", "layer", "validity", "bbox"]

    obj = sc.doc.Objects.Find(obj_id)
    if obj is None:
        return {"error": "Object not found"}

    geom = obj.Geometry
    result = {
        "id": str(obj_id),
        "type": geom.GetType().Name,
        "layer": sc.doc.Layers[obj.Attributes.LayerIndex].FullPath,
        "is_valid": geom.IsValid if hasattr(geom, 'IsValid') else True,
    }

    if "area" in analyses:
        props = rg.AreaMassProperties.Compute(geom)
        result["area"] = props.Area if props else None

    if "volume" in analyses and isinstance(geom, rg.Brep) and geom.IsSolid:
        props = rg.VolumeMassProperties.Compute(geom)
        result["volume"] = props.Volume if props else None

    if "centroid" in analyses:
        props = rg.AreaMassProperties.Compute(geom)
        if props:
            c = props.Centroid
            result["centroid"] = [c.X, c.Y, c.Z]

    if "bbox" in analyses:
        bbox = geom.GetBoundingBox(True)
        result["bbox"] = {
            "min": [bbox.Min.X, bbox.Min.Y, bbox.Min.Z],
            "max": [bbox.Max.X, bbox.Max.Y, bbox.Max.Z],
        }

    return result
```
