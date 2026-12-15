---
name: 3body-photomontage
description: "Make a hero photomontage (hero shot, photomontage, fotomontase, kolase render): a Blender render from the 3body-render engine with people and activity (orang, aktivitas, entourage), the real site photo as far background (foto tapak, panorama), depth haze, grade, editable layers and asset licences. Use when the owner wants a competition or presentation hero image, people in a render, or the real site behind the building. Do NOT use for a plain render, mood or camera study (3body-render), drawing sheets (3body-drafter) or modelling (3body-rhino-gh)."
---

# 3body-photomontage

The engine is `3body-render`. This skill adds the recipe, spec keys, and 2D composite; do not build a second render engine. Precedence: owner > `AGENTS.md` > this file.

## Workflow
1. **Recipe:** read `references/hero-recipe.md`. Ask only missing decisions: view, mood, activity, site photo.
2. **Spec:** write a `3body-render` spec with `people`, `output.passes`, `site.plate`, and `reference` (`references/layers.md`). Verify `site.plate` panorama/photo heading against `project.north_deg` and a site landmark so horizon silhouettes match the 3D model.
3. **Card:** `py -3 ../3body-render/scripts/gate.py card spec.json`. Show it with the people list and licences; render only after owner approval.
4. **Preview:** render via active Blender MCP if running, else ONE foreground call `py -3 ../3body-render/scripts/blender_client.py render spec.json` (never run a second Blender alongside MCP).
5. **Gate:** fix `gate_failed` rules and inspect visually: no person on planting, inside walls, blocking the entrance, or mismatched to the functional zone (e.g., seated figures in parking/circulation lanes), and no noisy auto-traced cutout edges.
6. **Final & composite:** set `approved_card` and `quality: final`, then run `py -3 scripts/composite.py spec.json <trace file>`. Fix any named `FAULT`.
7. **Deliver:** `<tag>-hero.png`, `<tag>-layers` folder, and its licence list (flag every `unrecorded` licence).

## Rules
- Wait for a render in one call; never poll or end the turn mid-render. Budget: 3 preview rounds + 3 composite rounds per view.
- Adjust haze, plate, or grade in the 2D composite instead of re-rendering 3D. A gate number is a fence, not a target.
- Add people only from the user's list or library with recorded licences, and label claims measured, inferred, or guess.

Hands off to: `3body-render`, `3body-rhino-gh`, `3body-drafter`. Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-photomontage --status ok|partial|failed --outputs <png and trace>`.
