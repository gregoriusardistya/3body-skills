# Grasshopper Foundations

## What Grasshopper Is

Grasshopper is a **visual programming environment** inside Rhino. You connect components on a canvas — each component takes inputs, processes data, and produces outputs. Change one input and the whole definition updates.

**Use Grasshopper instead of direct Rhino modeling when:**
- You need to iterate on parameters (spacing, count, angle)
- The design has a rule to encode ("distribute panels by area", "scale by distance")
- You're creating many repeated elements (arrays, grids, subdivisions)
- You want to explore design alternatives quickly

---

## The GH Canvas

- Double-click canvas > search for and add components
- `Ctrl+Z` > undo (separate from Rhino's undo)
- Middle-click drag > pan; scroll > zoom
- Components: **red** = error, **orange** = warning, **grey** = disabled
- Right-click component > `Preview` to toggle geometry display

---

## Components: Building Blocks

Every component has:
- **Input parameters** (left side)
- **Output parameters** (right side)
- **A function** that runs when inputs change

Add components: double-click canvas > type name (e.g., "Loft", "Divide Curve", "Area")

**Key categories:**

| Category | Contains |
|----------|---------|
| **Params** | Geometry inputs: Curve, Surface, Point, Number, Integer, Boolean, Text, Brep, Mesh |
| **Maths** | Arithmetic, ranges, series, trigonometry, remap |
| **Sets** | List operations, data trees, dispatch, sort, cull |
| **Curve** | Divide, offset, intersect, fillet, join |
| **Surface** | Loft, sweep, extrude, divide surface, isotrim |
| **Transform** | Move, rotate, scale, mirror, orient |
| **Intersect** | Curve/surface/brep intersection, containment |
| **Script** | Python 3, C# scripting components |

---

## Parameters: Inputs and Sliders

- **Geometry param**: Right-click > `Set one Brep` to load from Rhino
- **Number slider**: Right-click > `Edit` to set range. Drag to update live.
- **Panel**: Displays values; also text input
- **Boolean toggle**: True/False switch

---

## Wires: Data Flow

Wires connect outputs to inputs. Data flows left-to-right.

- **One output > many inputs**: broadcasts same data to all
- **Many outputs > one input**: use a Merge component
- **Type mismatch**: GH auto-converts (e.g., Brep to Curve via edge extraction) — often unexpected. Always check output types.

Right-click wire > `Disconnect` to remove.

---

## Data Structures

This is the core concept where most GH definitions break.

### Single Item
```
Number (5)  >  [Multiply]  >  Number (10)
Number (2)  >              >
```

### List
```
{0,1,2,3,4}  >  [Multiply by 2]  >  {0,2,4,6,8}
```

### Data Tree
A tree organizes data into **branches** identified by **paths** like `{0;0}`, `{0;1}`.

Dividing multiple curves produces a tree: one branch per curve.
```
Curve A > [Divide 5pts] > {0;0}: [A0, A1, A2, A3, A4]
Curve B > [Divide 5pts] > {0;1}: [B0, B1, B2, B3, B4]
```

If you loft these points without understanding the tree, GH lofts incorrectly or errors. See `gh-advanced.md` for tree operations.

---

## First GH Workflow

Goal: divide a curve into points and move each upward.

1. Add **Curve** param > right-click > Set one Curve from Rhino
2. Add **Divide Curve** > connect Curve param output to `C` input
3. Add **Number Slider** (range 2-50) > connect to `N` input
4. Add **Move** > connect Divide Curve's `P` (Points) to `G`
5. Add **Unit Z** > connect to **Amplitude** component
6. Add another **Number Slider** for height > connect to Amplitude's `A`
7. Connect Amplitude output to Move's `T`

Pattern: **input > transform > output**. Almost every GH definition follows this.

---

## Baking Geometry

GH geometry is preview-only — not in the Rhino document. To make permanent:
- Right-click component > `Bake` > choose layer
- In GHPython: `sc.doc.Objects.AddBrep(brep)` then `sc.doc.Views.Redraw()`

Baked geometry is decoupled from GH — changes won't update it. Bake only when satisfied.

---

## Common Beginner Mistakes

| Mistake | Result | Fix |
|---------|--------|-----|
| No input geometry set | Red error on null | Right-click param > Set geometry |
| Brep output to Curve input | Type mismatch | Add `Brep Edges` between them |
| Slider range too small | Values clipped | Right-click > Edit > increase max |
| Baking mid-iteration | Stale geometry in doc | Only bake final result |
| No intermediate preview | Can't debug | Right-click each component > Preview |
