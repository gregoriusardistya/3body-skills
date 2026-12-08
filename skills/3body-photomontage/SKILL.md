---
name: 3body-photomontage
description: "Make a hero photomontage (hero shot, photomontage, fotomontase, kolase render): a Blender render from the 3body-render engine with people and activity (orang, aktivitas, entourage), the real site photo as far background (foto tapak, panorama), depth haze, grade, editable layers and asset licences. Use when the owner wants a competition or presentation hero image, people in a render, or the real site behind the building. Do NOT use for a plain render, mood or camera study (3body-render), drawing sheets (3body-drafter) or modelling (3body-rhino-gh)."
---

# 3body-photomontage

The engine is 3body-render. This skill adds the recipe, the spec keys and the 2D composite. Do not make a second render engine. Precedence: the owner > AGENTS.md > this file.

## Workflow
1. Recipe: read references/hero-recipe.md. Ask only for decisions that are not in the request: view, mood, activity, site photo.
2. Spec: write a 3body-render spec with `people`, `output.passes`, `site.plate` and `reference`. Keys: references/layers.md.
3. Card: `py -3 ../3body-render/scripts/gate.py card spec.json`. Show it with the people list and licences. Render only after the user says yes.
4. Preview: `py -3 ../3body-render/scripts/blender_client.py render spec.json`, ONE call in the foreground.
5. Gate: fix the `gate_failed` rules and look at the image: no person on planting, in a wall or over the entrance.
6. Final: set `approved_card` and `quality: final`.
7. Composite: `py -3 scripts/composite.py spec.json <trace file>`. A FAULT names the cause. Fix the cause.
8. Deliver `<tag>-hero.png`, the `<tag>-layers` folder and the licence list in it. Tell the user each `unrecorded` licence.

## Rules
- Wait for a render in one call. Do not end the turn while it renders. Do not poll.
- Budget: 3 preview rounds, then 3 composite rounds for each render. Then stop and report.
- Change haze, plate or grade in the composite. Do not render the 3D again for a change that a layer can make.
- A gate number is a fence, not a target.
- Add people only from the user's list or library. Each one needs a recorded licence.
- Label claims measured, inferred or guess.

Hands off to: 3body-render (engine, camera, materials), 3body-rhino-gh (geometry), 3body-drafter (sheets). Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-photomontage --status ok|partial|failed --outputs <png and trace>`.
