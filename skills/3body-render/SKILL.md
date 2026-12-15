---
name: 3body-render
description: "Make architectural renders (render, visualisasi, perspektif) from the owner's Rhino or glTF model through one engine-free render spec: camera and lens (kamera), mood and sun (suasana), materials, and trees or people only when asked, then Blender Cycles (open interface) or Rhino Cycles on the GPU, with an automatic exposure and vertical check. Use whenever the owner wants a render, a perspective image, a mood or camera study, or mentions Blender, Cycles, render_spec, render_check or a black render. Do NOT use for drawing sheets, plans or sections (3body-drafter), or for modelling or changing geometry (3body-rhino-gh)."
---

# 3body-render

One spec drives any engine; design knowledge lives in `data/`. Precedence: owner > `AGENTS.md` > project handoff > this file.

## Workflow
0. **Site truth & tune:** verify EXIF coordinates, north, climate, and pure-sky HDRI for `site.plate` (`references/moods-materials.md`) before round 1. Run `py -3 scripts/tune.py "<request>" --model <glb> [--ref <image>] [--context <layer>] -o spec.json`. Ask <=3 questions (`references/prompting.md`).
1. **Spec & check:** write `spec.json` (`references/spec.md`, `references/camera-composition.md`, `references/moods-materials.md`) and pass `py -3 scripts/render_spec.py check spec.json`.
2. **Model & context:** export `.glb` via `scripts/rhino_export.py` (visible layers only; verify ground, contour, context layers first). Screenshot views raycast to ground (`eye = hit + 1.6 m`).
3. **Engine & proof first:** pass material, planting, and visual checks on ONE exterior proof (and ONE interior proof at `+1.3..1.8 EV` + fills) before batching. Use ONE Blender bridge (`blender_render` MCP if active, never launch a second via `scripts/blender_client.py`); never pause in text without an active timer. Rhino fallback: `backend_rhino.run(spec, doc)` in own slot.
4. **Check & gate:** run `py -3 scripts/render_check.py <view>.png`; compare `<ref>` with `scripts/look.py compare`. Stop after 2 rounds without gain. Finals need `reference`, `scripts/gate.py card spec.json`, and `approved_card` (`references/gate.md`). Report via `node ../../scripts/usage.mjs report --since 7 --skill 3body-render`.

## Rules
- **GPU always** (OptiX, CUDA, HIP, oneAPI); CPU fallback is a trace fault.
- **Extras & model planting:** add trees/people/context only when listed in spec; protect `source == "model"` placements (`reach_m`, `keep_model_view`) from scatter clearances (`references/moods-materials.md`). Context uses `context_style` (`muted|keep|hidden`).
- **Fresh matte hook materials:** match via `mat.get("3body_preset")`, log match counts, rebuild each round; keep raw concrete/grass matte (`references/moods-materials.md`), glazing emission moderate, grooves coarser than pixel size.
- **Batch & RAM stability:** chunk <=4 views with `save_as_mainfile`; relaunch bridged Blender before RAM > 15 GB. Keep Blender UI open (never `-b`, `BODY3_BLENDER_EXE`); never close owner's Blender/Rhino.
- **Outputs:** previews `round<N>.png` (`output.max_rounds`, default 3), finals `final-<tag>.png`. Use `luma_band` trim only when exposure is unset, and `fallback` ladder if blocked. After `timed_out`, check PNG/trace before retrying.
- **Assets & claims:** user library first (`scripts/asset_library.py`, `BODY3_ASSETS`, `references/asset-library.md`), Poly Haven for gaps; no machine paths/IDs in code. Label claims measured, inferred, or guess.

Hands off to: `3body-rhino-gh`, `3body-drafter`, `3body-thinker`. Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-render --status ok|partial|failed --outputs <every png and trace>`; scratch goes to a temp folder.
