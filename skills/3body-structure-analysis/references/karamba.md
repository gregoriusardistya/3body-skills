# Karamba3D analysis step (moved from SKILL.md; added 2026-11-17, SPA5 church)

- Before modelling: check the Karamba licence limits (stated in the original skill as trial = 20 beams, 50 shells per model; NOT verified in this audit — confirm against the installed licence). Design the model to the limit and keep the full model Locked in the .gh, or ask the owner for a licensed Rhino.
- Hand calc first (`calc.py`: weights, tributary, A-frame thrust H = V·L/(4h)); Karamba must match each load case sum before any picture is used. Report the % difference per column or leg.
- Folded-plate or A-frame roof: read the horizontal reaction at the leg tips; that is the thrust the floor slab, ties or walls must carry. Draw it on the lateral sheet.
- Live-MCP rules for GH/Karamba: `3body-rhino-gh/references/live-mcp-practice.md` §9; cite lessons by their text, not by number (numbers were renumbered once already).
- 2026-12-08 (SPA5): Karamba 3.1.60921 on this machine ran 2620 shells (licensed). Probe the full model first; do not assume the trial cap.
- Shell thickness study: sweep the thickness slider and split results into column-head zone (<3 m) and field; point-supported heads give peaks that grow with thickness and must not decide the field thickness.
- Equivalent static seismic: add Gravity loads (Cs,0,0)/(0,Cs,0) as cases EX/EY. Match component inputs by Name, expire the load-case param, and assert the load text before reading results.
