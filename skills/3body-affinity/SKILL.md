---
name: 3body-affinity
description: "Arrange a finished Rhino drawing sheet in Affinity from the drafter's handoff file: template frame, view window, callout column, PNG and PDF export. Use when the owner asks to lay out or finish a drafted sheet in Affinity, or mentions affinity_job. Do NOT use to draw or change linework (3body-drafter, 3body-rhino-gh), or to add entourage, trees, textures or context unless the spec's extras list names them."
---

# 3BODY Affinity (arrange only)

Input: the handoff file the drafter writes next to the Rhino PDF (schema in `3body-rhino-gh/references`). Never draw linework: every line, zone, panel and anchor comes from Rhino with its Rhino id.
- Affinity must be open (Store app `Canva.Affinity`): `list_sdk_documentation` answers, else ask the owner to open it.
- `py -3 3body-rhino-gh/scripts/handoff.py check <handoff> --spec <spec>` must pass.
- `py -3 scripts/affinity_job.py --handoff <handoff>` stages the template and PDF and writes `job.js`; run it with MCP `execute_script`. Exit 2: relay the fault, never patch the handoff. Line faults go back to the drafter.
