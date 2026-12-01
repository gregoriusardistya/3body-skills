# Troubleshooting Guide — Rhino & Grasshopper

For each error: **Symptom > Root Cause (Five Whys) > Fix > Prevent**.

---

## Rhino: Invalid BRep After Boolean

**Symptom:** BooleanDifference returns nothing, or `Check` reports invalid geometry.

**Root cause chain:**
1. Boolean can't compute intersection curves
2. BReps are coplanar, tangent, or cutter doesn't pass fully through target
3. Cutter was placed flush with a target face

**Fix:**
- Run `Check` and `SelBadObjects` before Boolean
- Scale cutter 110% to ensure full penetration
- Run `RebuildEdges` and `MergeAllFaces` on inputs
- Ensure both objects are closed solids (`IsSolid`)

**Prevent:** Always oversize cutters. Never place cutter face flush with target.

---

## Rhino: BRep Has Naked Edges (Not Solid)

**Symptom:** `ShowEdges > Naked Edges` shows magenta edges. Boolean requires solid.

**Fix sequence:**
1. `ShowEdges` — identify naked edges
2. `ZoomSelected` — zoom to problem area
3. `RebuildEdges` — recompute edge curves from surface intersection
4. `JoinEdge` — join within custom tolerance (use sparingly)
5. For real gaps: model a patch surface, then `Join`
6. For planar holes: `Cap` closes all planar holes at once

---

## Rhino: Tolerance-Related Gaps

**Symptom:** Surfaces that should meet have a gap; Join fails.

**Root cause:** Surfaces created by different operations don't share edge definitions. Visual proximity does not equal mathematical coincidence.

**Fix:**
- Check tolerance: `File > Document Properties > Units`
- Temporarily increase tolerance for stubborn joins, then reset
- `ShrinkTrimmedSrf` + `RebuildEdges` then retry Join
- For persistent gaps: `BlendSrf` for transition surface

---

## Grasshopper: Data Conversion Failed

**Error:** `"Data conversion failed from [TypeA] to [TypeB]"`

| From | To | Cause | Fix |
|------|-----|-------|-----|
| Brep | Curve | Surface output to curve input | Add `Brep Edges` > `Naked Edges` |
| Surface | Brep | Component needs Brep | Use `Brep` param or `Boundary Surfaces` |
| Number | Integer | Float slider, int expected | Right-click slider > Integer |
| Text | Number | Panel has text | Replace with Number param |
| Mesh | Brep | Analysis needs Brep | Add `Mesh > Brep` component |

**General fix:** Hover wire to see output type. Hover input to see expected type. Insert conversion component.

---

## Grasshopper: Data Tree Length Mismatch

**Symptom:** "List item index out of range" OR geometry is scrambled.

**Root cause:** Two inputs have different tree structures. One was flattened, the other wasn't.

**Diagnostic:**
1. Add Panel to each input wire — check item count
2. Add Param Viewer — compare tree path structure
3. Verify branches have matching item counts

**Fix:**
- Trace back to where structures diverged, add matching Flatten/Graft
- Single-branch vs N-branch: graft the single-branch or flatten the other
- Use `List Item` with `Wrap = True` for safe index access

---

## Grasshopper: Null Geometry Propagation

**Symptom:** Component far downstream is red, but the real problem is upstream.

**Pattern:** Null travels silently through lists until a component can't handle it.

**Fix:**
1. Right-click each component > Preview — find last one showing geometry
2. Next component after that is where null is produced
3. Common null sources:
   - `List Item` accessing out-of-range index
   - `Brep Edges` on non-Brep input
   - `Curve | Curve` intersection finding nothing (empty list)
   - GHPython returning `None` on error path

**Safe null handling in GHPython:**
```python
import Grasshopper.Kernel as ghk

if brep is None:
    area = None
    ghenv.Component.AddRuntimeMessage(
        ghk.GH_RuntimeMessageLevel.Warning,
        "Input brep is null — check upstream"
    )
else:
    props = Rhino.Geometry.AreaMassProperties.Compute(brep)
    area = props.Area if props else None
```

---

## Grasshopper: Infinite Solve / Frozen Canvas

**Symptom:** GH hangs, Rhino unresponsive.

**Causes:**
- Script component infinite loop
- Galapagos running without escape
- Component with 10k+ branches solving on every slider move

**Fixes:**
- Press `Escape` — usually breaks the solve
- Add escape test in GHPython:
```python
import scriptcontext as sc
for i in range(large_number):
    sc.escape_test()  # raises exception on Escape
    # ... computation
```
- Right-click sliders > `Numeric input` (prevents live solve per drag)
- Use `Data Dam` component to manually control solve timing

---

## Grasshopper: Solve Order Issues

**Symptom:** Script component reads from Rhino doc and gets stale data.

**Cause:** GH solves in dependency order, but `sc.doc` reads bypass this.

**Fix:** Don't read from `sc.doc` inside GHPython during solve. Pass geometry as GH parameters. For bake/read from Rhino, use Solution End event or separate trigger.

---

## GHPython: "Object Has No Attribute"

| Error | Cause | Fix |
|-------|-------|-----|
| `NoneType has no attribute X` | Input is null | Add `if x is not None:` check |
| `'Brep' has no attribute 'Vertices'` | Wrong API path | Use `brep.Vertices` (BrepVertexList) |
| `'str' has no attribute 'X'` | Input is text, not geometry | Check type hint on component input |
| `module has no attribute X` | Wrong namespace | Verify exact RhinoCommon class path |

**Always type-check inputs:**
```python
import Rhino.Geometry as rg
import Grasshopper.Kernel as ghk

if not isinstance(x, rg.Brep):
    ghenv.Component.AddRuntimeMessage(
        ghk.GH_RuntimeMessageLevel.Error,
        f"Expected Brep, got {type(x).__name__}"
    )
    result = None
else:
    # safe to operate on x
    pass
```

---

## SubD: Common Issues

| Issue | Fix |
|-------|-----|
| SubD won't Boolean | Convert to BRep first: `ToBrep()` or `_ToNURBS` |
| SubD from mesh looks wrong | Input mesh needs clean quads — run `QuadRemesh` first |
| SubD creases not appearing | Use `SubDCrease` command, select edges |
| SubD to BRep has too many faces | Normal — each SubD face becomes a NURBS patch |
