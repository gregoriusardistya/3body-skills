# Drawing types -> engine, scale, line grouping, what must appear
| Type | Engine | Typical scale | Must appear |
|---|---|---|---|
| Denah (plan) | dxfkit | 1:50 / 1:100 | grid bubbles + dimension chains, cut at +1.0-1.5 m, door swings, level markers, north arrow, room tags, section marks |
| Tampak (elevation) | dxfkit | 1:50 / 1:100 | level lines, ground line extra-wide, material hatch/tone, grid axes |
| Potongan (section) | dxfkit | 1:20 / 1:50 | cut extra-wide, levels, beyond elements thin, key to details |
| Potongan prinsip (principle) | dxfkit or inline SVG | none/1:50 | ONE idea: load path or weatherline; max 5 elements; arrows for force/air/water |
| Potongan teknikal (detail) | dxfkit example_section.py | 1:1-1:20 | layers hatched, fixings, tolerances/slots, dimensions, hatch legend, status |
| Isometri / aksonometri | axon.py | none or scale on axes | cut faces hatched, tags, ISO 128-43 axes |
| Exploded axo | axon.py exploded= offsets along ONE axis | none | assembly order numbers |
| Potongan perspektif | 3D model render (Blender/Rhino via device) or axon cabinet | - | cut face hatched, interior visible |
| 3D model | Rhino/Blender through device bridge; NEVER overwrite user .3dm - copy | - | layers named like DXF |
Scale rule: choose smallest scale where the thinnest element >= 0.5 mm paper (`Farrelly 2008` p.36-66).

## Scale x Level of Detail (`standard.json` `scale_lod`)
- `1:500` (urban/site): massing footprints, boundaries, roads, north, scale bar; omit partitions, swings, hatches.
- `1:200` (site/complex): contours, 2-point setbacks (`Wakita Ch.5`), circulation, footprints; simplify wall thicknesses & openings.
- `1:100` (building general): structural grid, partitions, door swings, stair arrows, ground line, **solid poché** (`Ching p.160`).
- `1:50` (building detailed): true wall thickness, 3-tier exterior dimensions (`Wakita Ch.6`), fixtures/furniture, dashed overhead (`A-HIDD-OVERHEAD`), **tone or hatch poché**.
- `1:20` (interior/assembly): framing + lining layers, cabinetry, ducts, material hatches, datum dims (`Deplazes 2005`).
- `1:10` / `1:5` (construction detail): all build-up layers, barriers/membranes, fixings, break lines, margin keynotes, hatch legend (`Wakita Ch.12`).
- `1:2` / `1:1` (component): true full-size geometry, clearances, fasteners, omit distant room context.

## Working vs Presentation Separation (`standard.json` `drawing_checklists`)
- **Working (`working`):** strip pictorial cast shadows, trees, cars, flowers, and decorative people from elevations/sections (`Wakita Ch.9`); enforce exterior dimension chains, grid bubbles, overhead dashed lines, levels, and callouts.
- **Presentation (`presentation`):** keep clear cut poché (`LTL 2016`), depth lineweights/shadows (`Ching Ch.6`), performance arrows or active scale figures, and editorial whitespace (`Poulin`).
