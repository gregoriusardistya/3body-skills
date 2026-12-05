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
| 2026-12-02 | First test model: `SPA 4/DIGITAL ASSETS/DON BROK.3dm` (site not in Lembang; owner correction 4 Dec 2026). Lembang site test: `SPA 5/Desain Gereja 5.3dm`. |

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

## 7. Site context (owner decision 3 Dec 2026: source B, open data, is a preset; the preset works for any location; the first test site is Desain Gereja 5, Lembang)
The owner asked for real 3D context around the model. There are two sources:

| Source | Realism | Conditions |
|---|---|---|
| A. Google Photorealistic 3D Tiles (Map Tiles API) | High, where Google has coverage. Coverage in Lembang is not confirmed. | The owner supplies a Google Cloud API key with billing, as an environment variable. Each render must show the Google attribution. Google terms do not allow a permanent copy of the tiles. |
| B. Open data, any location on Earth: terrain from Copernicus GLO-30 (global, 30 m), buildings and roads from OpenStreetMap (global), ground texture from a global cloud-free satellite mosaic (for example Sentinel-2 cloudless). A regional source replaces the global one only when the site is inside its area (for example DEMNAS 8 m inside Indonesia); the list of regional sources is data (`data/site_sources.json`), not code. | Medium. Real terrain and real ground colour; buildings are simple blocks. | Free, open licences; the trace records each source and its attribution. The location comes from the project profile, never from the plugin. |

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
1. Context source: decided 3 Dec 2026, B (open data) as a preset; A is not used.
2. Asset source: decided 3 Dec 2026, the user's own asset library first (a `catalog.jsonl`; its root comes from the spec, env `BODY3_ASSETS` or the user config, never from the plugin), Poly Haven CC0 only for gaps. Read only. The plugin holds roles and generic queries, never paths or library ids.
3. Blender file route: the McNeel `import_3dm` add-on (recommended) or glTF export from Rhino?

## 10. Framing system (plan, 4 Dec 2026)
Layers, from the bottom: purpose → project profile → probe → shots → engine → checks.
- **Purpose** (`purpose`: presentation | design-check; default presentation). Defaults for each purpose are in `data/framing.json`.
- **Project profile** `_render-3body/project.json` beside the model: `context` and `ignore` layer globs, location, north, default purpose. Every spec inherits it. Subject = all layers that are not context or ignore. When the split is not clear, everything is subject and the trace gets `framing_warning`.
- **Probe** `<model>.probe.json`, keyed by the model sha256: box, area and count for each layer, units, up axis, north. Facts only, no decisions.
- **Shots**: automatic eye-level hero (1.6 m, 35 mm, vertical correction) and aerial overview; distance fits the subject box with a 10–30% margin; 24 mm only as a recorded fallback. A blocked view turns 15° steps, up to ±60°.
- **Light**: presentation = low sun 15–25° at about 45° to the main facade, from the real location; design check = neutral overcast.
- **Context style**: muted (presentation), keep (design check), hidden.
- **Checks**: station point and vertical drift, light hierarchy (histogram spread), colour envelope (≤3 main hues), site fill 25–70%; "space of wonder" is a review line for the owner.
- Slices: S0 commit current work; S1a project profile, probe writers, `project.resolve`, overlay loader, `framing.json`; S1b reference analyzer (section 13), `lexicon.json`, prompt tuner (section 11); S2 automatic shots and light; S3 engines and checks; S4 open-data site preset (section 7, any location); S5 live test on Desain Gereja 5 and the efficiency benchmark (section 14).

## 11. Prompt tuner
It turns a short request into a complete render prompt that fits this system.
- **Input**: the fields the agent reads from the user's words (it can be one line), the project profile, the probe, and the data presets.
- **Output**: (1) the complete prompt in the template of `references/prompting.md`, (2) the spec draft, (3) at most 3 questions, only for facts that block a correct render.
- **Source of each field**, shown in the prompt: `[you]` the user said it, `[project]` profile, `[model]` probe, `[default]` purpose preset.
- **Rules**: never invent site facts (location, north, context layers): take them from the profile or the probe, or ask. Never invent the story: offer the purpose default and mark it `[default]`. A field without a value and without a default becomes a question. The user can accept the tuned prompt with one word.
- **Split**: the agent reads the words (SKILL.md step 0); `scripts/tune.py` (pure, tested) fills the fields, applies the rules and writes the questions. No language parsing in code.

## 12. Module design (4 Dec 2026)
Rule for data: a field must set an engine parameter or be checked by `render_check`; otherwise it is guidance in `references/`. Every data file has a schema test.
| Module (pure unless noted) | Interface | Hides |
|---|---|---|
| `project.resolve(model, spec) -> Context` | units, north, location, layer roles, subject and context boxes, warnings | project.json, probe sha256 check, `context`/`ignore` globs, fail safe, trimmed boxes, inheritance |
| `framing.shots(ctx, purpose, cues, data, clear) -> views` | `clear(eye, target) -> blocked share` is the only engine seam (Blender BVH, Rhino rays, test fake) | 35 mm default, distance for a 10-30% margin, 24 mm fallback, ground ray for eye height, 15° turns, predicted fill, sun at about 45° to the facade |
| `look.analyze(pixels) -> Look`, `look.compare(a, b) -> deltas` | a numpy RGB array in (a file or Blender pixels) | see section 13 |
| `tune(intent, model) -> Card` | intent JSON in, card out | lexicon, presets, project, probe, reference look, source tags, at most 3 questions |
| `site.fetch(location, radius) -> files` (network) | location in, context layer out | sources from `site_sources.json`, regional before global, cache, height offset to the model anchor, attribution |
The probe is written by `rhino_export` and by the Blender backend; `project.resolve` reads it. Data files: `framing.json` (purpose presets and defaults), `lexicon.json` (words to existing preset names and small overrides), `site_sources.json`; `materials.json` gains `roughness_variance` and `bevel_mm` only. One loader merges plugin data, then the user overlay (`<LOCALAPPDATA>/3body/<file>.json`), then the project profile.
Cut: a separate engine-invariants file, a material taxonomy file, a stage-scene script, invented joints, reveals and weathering (the model is the truth), and project design content that is not render logic.

## 13. Reference analyzer (`look.py`)
It turns a reference image into targets that this system can set and check, and it compares each render with the reference.
- **Measured by code** (`[measured]`, numpy only, about 100 lines): mean luminance and clipping; light spread (5th to 95th percentile of luminance; shadow and highlight share); main colour groups (small k-means on a 64 px copy in Lab: up to 3 hues and their share); warm or cool balance (mean Lab b of mid tones, mapped to a kelvin suggestion); saturation; depth haze (contrast of the top half against the bottom half); verticals and horizon only as an optional step.
- **Seen by the agent** (`[seen]`, SKILL.md): subject position and size in the frame, eye level or aerial, lens feel (wide, normal, long), sun side and height, foreground framing, leading lines, people. The agent writes these as fields, never as prose; code turns the subject box into frame share and thirds position.
- **Output** `reference.look.json` beside the reference: each field with its source tag and the spec field it suggests (exposure, mood, kelvin, haze, palette target, framing). The user's "take / ignore" picks which fields become targets.
- **Use**: `tune` reads it as source `[reference]`. `render_check` calls `look.analyze` on every render and `look.compare` against the targets, so each round reports how close it is (luminance, spread, palette distance, haze, subject share). `render_check` uses `look.py` and keeps no second image reader.
- **Rules**: no learned model and no network; the same function measures a reference and a render; a field that cannot be measured or seen with confidence is left out, not guessed.

## 14. Efficiency (target: at least 35% cheaper than native Claude, at equal or better quality)
Scope: the cost of USING the skill for a render request, not the cost of building it. First measured use (4 Dec 2026, Desain Gereja 5, Sonnet render agent, today's skill): 135k tokens, 46 tool calls, 8.7 min from request to the final image; of that, GPU render time was under 1 min and the glTF import 56 s; most calls went to camera trial and error (4 previews), polling and a Blender restart. Target for the same request after S1-S3: at most 15 tool calls and 60k tokens, and an image that passes the checks.
**Metric**: cost per accepted image = USD (API-equivalent) and tool calls from the start of the request to an image that passes `render_check` and the `look.compare` targets. Also tracked: turns, tokens, wall time, rounds.
**Baseline**: the same tasks done by "native Claude": the same model with the official Blender MCP, no skill, the same one-line request. Measured, never assumed.
**Benchmark** `evals/render-bench/`: 3 tasks (reference match on DON BROK, whole site on Desain Gereja 5, design check), each run once with the skill and once native in fresh sessions; `usage.mjs bench` compares them. Gate: cost and tool calls at least 35% lower, pass rate not lower. The result is stored as a ratchet: later versions may only improve it.
**Levers** (each one lands in the slice named):
1. One compiled call per render: `tune` writes the full spec; the MCP tool `blender_render(spec, wait=true)` waits in the server and returns a short trace (about 300 tokens). No polling turns, no bpy code written by the agent. (S1b, S3)
2. Numbers before pictures: rounds are judged by `look.compare` numbers; an image goes to the model only for the final or when the user asks, at 512 px. (S1b, S3)
3. Preview ladder: previews at 480 px and 32 samples with denoise; one final at full size with adaptive sampling. Values in `framing.json`. (S2)
4. Stop rule: stop tuning when the targets are met, or after 2 rounds without improvement; at most 4 previews. (S1b)
5. Caches: probe by sha256, glTF import kept in the open Blender between rounds, assets and site data on disk; a round that changes only camera, light or materials does not import again. (S1a, S3)
6. Model routing: the render agent runs on Sonnet (Haiku when the spec is complete and only needs running); the orchestrator only checks results. Brief at most 15 lines; the agent reads SKILL.md first and a reference file only when its step needs it. (all)
7. Questions first: at most 3 blocking questions before the first render prevent rework rounds. (S1b)
8. Short outputs everywhere: tools return JSON summaries; logs are capped. (S3)
