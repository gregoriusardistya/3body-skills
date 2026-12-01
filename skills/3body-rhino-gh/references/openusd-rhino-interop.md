# OpenUSD And Rhino Interop

Use this when the user mentions USD/OpenUSD, Rhino 8 USD import, Omniverse,
OBJ/STL/3DM fallback, or converting OpenUSD-style design logic into
Rhino-compatible geometry.

## Ground Truth

Rhino and OpenUSD think differently:

- Rhino is a NURBS/Brep/SubD modeling document with layers, object attributes,
  commands, and RhinoCommon geometry.
- Grasshopper is a dataflow graph with data trees and parametric dependencies.
- OpenUSD is a composed scene graph with layers, prim paths, composition arcs,
  metadata, payloads, variants, schemas, and render/material bindings.

Confirm the channel before code:

- Rhino 8 Script Editor: RhinoCommon Python 3.
- Grasshopper: GH Python/C# component and data tree logic.
- OpenUSD: `pxr` Python or Omniverse Kit/`omni.usd`.
- File fallback: `.3dm`, `.obj`, `.stl`, `.usd/.usda`, or `.usdz`.

## Rhino 8 USD Rule

Do not assume Rhino 8 can import USD on every platform. If the user needs Rhino
8 editing, prefer `.3dm` when Rhino/rhino3dm is available, or `.obj`/`.stl` as
mesh fallback. If the user needs OpenUSD composition, generate `.usda/.usd` and
explain that Rhino fallback formats cannot preserve variants, payloads,
references, or full metadata.

## Trimmed Plane Strategy

For architectural panels and facade surfaces, model the intent as bounded planar
regions:

1. Store stable identity: name, OpenUSD-style path, kind, material.
2. In RhinoCommon, create a planar Brep from a closed boundary.
3. For OBJ/STL, triangulate the same boundary cleanly.
4. Write a sidecar manifest when format metadata is weak.

## Failure Modes

- Writing `pxr` code and expecting it to run in Rhino Script Editor.
- Writing RhinoCommon code and expecting it to run in plain CPython.
- Exporting STL and expecting materials, hierarchy, or variants to survive.
- Treating a Rhino layer as equivalent to a USD layer.
- Meshing too early when the user needs editable Rhino surfaces.
