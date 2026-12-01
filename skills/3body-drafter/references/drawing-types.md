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
Scale rule: choose smallest scale where the thinnest element >= 0.5 mm paper.
