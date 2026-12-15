---
name: 3body-affinity
description: "Arrange a finished Rhino drawing sheet in Affinity from the drafter's handoff file: template frame, view window, callout column, PNG and PDF export. Use when the owner asks to lay out or finish a drafted sheet in Affinity, or mentions affinity_job. Do NOT use to draw or change linework (3body-drafter, 3body-rhino-gh), or to add entourage, trees, textures or context unless the spec's extras list names them."
---

# 3BODY Affinity (arrange only)

Input: the drafter's handoff file (or direct native edits when project rules override). Never invent linework: geometry comes from Rhino. Load `references/live-mcp-rules.md` before live MCP edits.
- Affinity must be open (Store app `Canva.Affinity`); if closed, launch it.
- For handoff jobs: `py -3 3body-rhino-gh/scripts/handoff.py check <handoff> --spec <spec>` must pass, then `py -3 scripts/affinity_job.py --handoff <handoff>` stages files on Desktop and writes `job.js` (`affinity_layout.py` plans the callout column and refuses crossing leaders). Exit 2: relay the fault; never patch the handoff.
- **MCP protocol:** read the SDK `preamble` in a separate step before `execute_script` (and after every compaction); never run parallel `execute_script` calls.
- **Large documents:** mutate at most ONE spread per heavy `execute_script`, run `doc.save()`, verify `isDirty === false`, and end with `render_spread` visual inspection.
- **Active file & layers:** always keep the real master `.af` saved and open (never leave test/scratch copies open). Inspect actual layer names and bottom-to-top order on the spread before inserting nodes, and hide old groups by explicit group name rather than bounding box.
- No title bar unless `title_bar` is set. Panel markers are anchors. Report `long_leaders`.
