---
name: 3body-affinity
description: "Arrange a finished Rhino drawing sheet in Affinity from the drafter's handoff file: template frame, view window, callout column, PNG and PDF export. Use when the owner asks to lay out or finish a drafted sheet in Affinity, or mentions affinity_job. Do NOT use to draw or change linework (3body-drafter, 3body-rhino-gh), or to add entourage, trees, textures or context unless the spec's extras list names them."
---

# 3BODY Affinity (arrange only)

Input: the drafter's handoff file. Never draw linework: all comes from Rhino.
- Affinity must be open (Store app `Canva.Affinity`); if closed, launch it.
- `py -3 3body-rhino-gh/scripts/handoff.py check <handoff> --spec <spec>` must pass.
- `py -3 scripts/affinity_job.py --handoff <handoff>` stages files and writes `job.js`; read the SDK `preamble`, then `execute_script` with `require(<job.js>)`. Exit 2: relay the fault; never patch the handoff.
- `affinity_layout.py` plans the callout column; crossing leaders are refused. End with one `render_spread`.
- No title bar unless the spec sets `title_bar`. Panel markers are anchors. Say `long_leaders`.
