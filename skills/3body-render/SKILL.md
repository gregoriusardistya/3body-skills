---
name: 3body-render
description: "Make architectural renders (render, visualisasi, perspektif) from the owner's Rhino or glTF model through one engine-free render spec: camera and lens (kamera), mood and sun (suasana), materials, and trees or people only when asked, then Blender Cycles (open interface) or Rhino Cycles on the GPU, with an automatic exposure and vertical check. Use whenever the owner wants a render, a perspective image, a mood or camera study, or mentions Blender, Cycles, render_spec, render_check or a black render. Do NOT use for drawing sheets, plans or sections (3body-drafter), or for modelling or changing geometry (3body-rhino-gh)."
---

# 3body-render

The same spec gives the same image on any engine. Design knowledge (moods, materials, lenses, trees, extras) is data in `data/`; scripts only apply it. Precedence: the owner > AGENTS.md > this file.

## Workflow
0. Tune: `py -3 scripts/tune.py "<the user's words>" --model <glb> [--ref <image>] [--context <layer>] -o spec.json`. Show the summary, ask its questions (at most 3). How: references/prompting.md.
1. Spec: write `spec.json` with the keys in references/spec.md. Camera: references/camera-composition.md. Presets: references/moods-materials.md.
2. Check: `py -3 scripts/render_spec.py check spec.json`. Fix each FAULT; never render a failing spec.
3. Model: Blender reads the .glb from `rhino_export.py` (object name = layer path). Rhino reads the .3dm in its own units. From the owner's open Rhino, use `rhino_export.export_live(doc, out, plants=[globs])`: visible layers only, the doc is not changed; proxy plants become positions for the `planting` key.
   - A view the user marks on a screenshot: cast a ray from the same viewport through that pixel to the ground, eye = hit + 1.6 m, give an explicit camera with its own view name (framing does not move it).
4. Engine, Blender first:
   - Blender: ONE call `py -3 scripts/blender_client.py render spec.json [--timeout s]` (MCP: `blender_render`). It launches, waits and prints a short JSON (`ok`, `png`, `trace`, `timed_out`); do not poll. `blender_scene`, `blender_screenshot`, `blender_run` only to inspect a fault.
   - Rhino: `backend_rhino.run(spec, doc)` in your own Rhino slot.
5. A preview always runs this call in the foreground (tool limit 600 s). Do not end the turn while it renders. Use a background shell only for `quality: final`.
6. Check: `py -3 scripts/render_check.py <view>.png`; with a reference, `py -3 scripts/look.py compare <view>.png <ref>` gives the next changes. Stop when no change is left or after 2 rounds without gain. Look at the final image only.
   - Final gate: set `reference`; `blender_render` lists `gate_failed` each round (CLI: `gate.py check`). Show `gate.py card spec.json`; after the user says yes, set `approved_card`. A final that fails a rule is refused. Rules: references/gate.md.
7. Compare rounds: `node ../../scripts/usage.mjs report --since 7 --skill 3body-render`.

## Rules
- GPU always (OptiX, then CUDA, HIP, oneAPI). The trace records `device`, `compute_type`, `gpu_names`; a CPU fallback is a fault.
- Add extras (trees, people, cars, context) only when the spec lists them. The checker enforces it.
- Context layers take `context_style` (data/framing.json: muted, keep, hidden); subject layers never change.
- A hero blocked after the turns takes the `fallback` ladder (raised eye, closer, aerial; trace `hero_fallback`); a preview with median luminance outside `luma_band` renders once more with trimmed exposure (trace `exposure_trim`; never when the spec sets the exposure); the trace `timing` gives seconds per step.
- Blender runs with its interface open so the owner sees the render; never use `-b`. Launch with `blender_launch` or `blender_client.py launch` (path: `BODY3_BLENDER_EXE`).
- A preview writes `round<N>.png` (`output.round`), a final `final-<tag>.png` (`output.tag`). A final is never written over.
- Assets: the user's library first (`scripts/asset_library.py`, read only; root and ids from the spec, env `BODY3_ASSETS` or `<LOCALAPPDATA>/3body/assets.json`; references/asset-library.md), Poly Haven only for gaps. No machine path or asset id in the plugin. The trace lists `asset_roles`, `assets_used` (id, licence) and `asset_fallback`.
- Never close the owner's Blender or Rhino; close only a Blender you launched.
- Round budget: `output.max_rounds` (default 3) preview rounds per view. Then stop and report, or add `--override "<reason>"`. A changed plugin script or `--fresh` starts a new Blender; use RAM numbers only when the trace has `fresh_process: true`. After `timed_out`, look for the PNG and trace before any new render.
- Label claims measured, inferred or guess; take seconds, device and scores from the trace.

Hands off to: 3body-rhino-gh (geometry, named views), 3body-drafter (sheets with a render), 3body-thinker (costly look choices). Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-render --status ok|partial|failed --outputs <every png and trace>`; scratch goes to a temp folder.
