# Blueprint: skill 3body-render

Status: R1 and R2 are done. R3 to R5 wait for owner review. Written in ASD-STE100 style.

## 1. Goal
Make realistic renders, or renders in the style that the user asks for, from the user's own 3D files.
The domain is architecture: camera and photography, mood and light, composition, materials.

## 2. Owner decisions
| Date | Decision |
|---|---|
| 2026-12-02 | Use two engines with one spec: Rhino 8 Cycles and Blender Cycles. |
| 2026-12-02 | The user must see the modelling and the rendering in real time. Blender runs with its interface open. Do not use background mode (`blender -b`). |
| 2026-12-02 | Write the skill, the references and the code comments in ASD-STE100 English. Keep the code base clean and lean. |
| 2026-12-02 | First test model: `SPA 4/DIGITAL ASSETS/DON BROK.3dm`. Site: Taman Lembah Dewata, Lembang. |

## 3. Facts about this computer [measured, 2026-12-02]
- Rhino 8 Cycles works. One 1600 × 1067 preview render takes 45 s.
- Blender is not installed. The BlenderMCP server is not connected. `uvx` 0.11 is available.

## 4. What we take from the blender-skills reference (arjun988, MIT)
- Take: one entry skill, a short SKILL.md, references that load only when necessary, fixed object names (`CAM_`, `LGT_`, `MAT_`, `COL_`), MUST and MUST NOT rules.
- Do not take: 94 separate skills, and skills without scripts. Without scripts the result depends on the LLM and you cannot make it again.

## 5. Architecture
One spec, one engine-free core, one thin adapter for each engine.

```
skills/3body-render/
  SKILL.md                 ≤50 lines: when to use, the flow, the limits
  references/              camera-photography, light-mood, composition, materials, render-settings
  data/                    moods, materials, lenses, extras (knowledge is data, not code)
  scripts/
    render_spec.py         check and normalize render_spec.json            (R1, done)
    render_core.py         sun position, shift-lens camera, lights, material plan, trace  (R2, done)
    backend_rhino.py       Rhino 8 Cycles adapter                           (R2, done)
    backend_blender.py     Blender Cycles adapter                           (R2b)
    render_check.py        image checks: exposure, black or white frames, vertical drift  (R5)
```

Flow: 3D file → `render_spec.json` → `render_spec.py check` → backend → image + `<view>.trace.json`.

Rules for the adapters:
- An adapter only translates the core's numbers into engine calls. It holds no design knowledge.
- The engine shows its work. Rhino opens its render window. Blender opens its interface and its render window.
  - With an agent: BlenderMCP sends `bpy` code to the open Blender. The render runs with `INVOKE_DEFAULT`, so the user sees each sample.
  - Without an agent: `blender --python backend_blender.py -- spec.json`. This opens the interface. Do not add `-b`.
- Each render writes a trace (spec, model SHA-256, engine version, camera, light, vertical drift). With the trace you can make the same image again.

## 6. Rules from the owner's preferences
- Use only geometry from the owner's file. Add people, trees, cars, context or textures only when `extras` in the spec names them.
- A camera comes from a named view in the model, or the spec gives it explicitly. Do not guess a camera.
- Keep verticals vertical by default (shift-lens correction). The trace records the drift in pixels.
- A render is a raster image. Do not use it in place of line drawings on a sheet.

## 7. Site context: Taman Lembah Dewata (decision for the owner)
The owner asked for real 3D context around the model. There are two sources:

| Source | Realism | Conditions |
|---|---|---|
| A. Google Photorealistic 3D Tiles (Map Tiles API) | High, where Google has coverage. Coverage in Lembang is not confirmed. | The owner supplies a Google Cloud API key with billing, as an environment variable. Each render must show the Google attribution. Google terms do not allow a permanent copy of the tiles. |
| B. Open data: terrain (DEMNAS 8 m or Copernicus 30 m), satellite image as ground texture, OSM buildings | Medium. Real terrain and real ground colour; buildings are simple blocks. | Free. Open licences. 3body-peta already has the tools. |

Recommendation: start with B for every render. Add A as an option when the owner gives a key and accepts the attribution.
The spec lists the context as `extras: ["context-buildings", "ground-texture"]`, so context never appears without a request.

## 8. Slices (≤400 diff lines each, tests first)
| # | Content | Evidence |
|---|---|---|
| R0 | Owner installs Blender and the BlenderMCP add-on, and adds the server to the MCP configuration. | `get_scene_info` answers in a session. |
| R1 | `render_spec.json` schema and checker. | 25 tests pass. Done (98d3573). |
| R2 | Core and Rhino backend: camera, shift lens, sun, materials by layer, trace. | 12 core tests pass. DON BROK renders in Rhino with 0 px vertical drift. |
| R2b | Blender backend with the same camera, in the open Blender interface. | Same framing as R2. |
| R3 | Mood: sun colour, sky, exposure, haze, interior lights. Fix materials inside blocks. | Four moods of one view, before and after. |
| R4 | Site context from source B (and A if approved). | DON BROK in its real terrain. |
| R5 | `render_check.py`, SKILL.md, references, `render` agent, trigger eval. | One end-to-end render that passes all checks. |

## 9. Open questions for the owner
1. Context source: B only, or B and A (Google key and attribution)?
2. Blender file route: the McNeel `import_3dm` add-on (recommended) or glTF export from Rhino?
