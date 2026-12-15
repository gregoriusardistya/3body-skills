# QA checklist (run after every build)
## Automatic (scripts)
verify_dxf.py, qa_text.py, mesh_check.py (only if OBJ asked). Fix only what they print.
## Visual pass (3 questions, answer each in one line)
1. Hierarchy: can I tell cut / beyond / hidden / hatch from 1 m away? (cut >= 2x beyond)
2. Depth: fixings, washers, beyond-cut outlines, key plan, dimension chains on every detail? Compare with the user's references when they gave any.
3. Reading: any note over geometry, any leader crossing a note, any scale text wrong, any member ending without a break/end?
## Break lines (ISO 128-24, thin)
Straight line extending ~3 mm paper past both faces + one Z/zigzag; hatch stops AT the line; member sides end at the line. Round/timber posts may use the S-curve. `Detail.member_break()`.
## Text
Caps, >= 2.5 mm paper (hard floor), notes stacked in margin columns, shoulder leaders at 45/60/90, one leader per note, never through another note.
## Failure log (reprimanded -> permanent)
- 2026-11 concrete drawn wrong (not AR-CONC) -> use dots+triangles.
- 2026-11 detail sheet thin vs reference -> richness checklist above.
- 2026-11 text overlapping geometry/other notes -> qa_text.py mandatory.
- 2026-11 wiggle break at column foot, hatch running through it -> member_break().
- 2026-11 OBJ not closed (shared-vertex/winding errors, names with spaces) and produced unasked -> opt-in + mesh_check.py.
- 2026-11 PDFs split per sheet -> sheetset.py, one PDF.
- 2026-11 title block said 1:5 (A1) on an A0 sheet -> derive from sheet, never type it.
- 2026-11 PDF exported via matplotlib: text became curves, no layers, lineweights in points on a page half the real size (A0 sheet came out 594 mm wide; strokes ~2.8x too thin) -> export_sheet.py + export_check.py.
- 2026-11 title block text/lines shared layers with frame and drawing text -> separate A-TITLE*, A-SHEET layers and category groups.
- 2026-11 note text 1.75 mm floor and ad-hoc wording -> floor 2.5, grammar in language-standard.md.
- 2026-11 detail quality varied by session -> detail-recipes.md required-elements gate + standard.json read at session start.
## Model-tier contract
Anything needing judgment lives in the brief/spec; anything deterministic lives in scripts. A Haiku/Gemma/Qwen run differs from Opus only in speed if: spec filled, scripts unchanged, all checks PASS.

## Failure log (margins / kop / stacking)
- Sheet margins: ISO 5457 = 20 left, 10 others. Office profile = 20/40/10/10 (user rule). Always ask: user kop? profile?
- Stacking bottom->top must be kop, hatch, drawing, symbol, dimension, text. export_check.py enforces it in PDF/SVG; DXF uses set_redraw_order.
- Plan at 1:50: thin members (rafter 60 mm = 1.2 mm paper) use narrow outline, else they read as black bars.
- Never claim ISO for the 40 mm bottom margin; label it office rule.

## Failure log (export, weights, annotation)
- Iso/plan edges all on one extra-wide layer -> black mass, no depth. FIX: lineweights.py policy + render_classed + per-entity widths. Never assign weight by layer alone.
- PDF text drawn with unembedded base-14 Helvetica inside stroke-state blocks -> viewer drew text as solid blocks. FIX: embedded Liberation Sans subset, each text in q..Q with 0 Tr, 0 w. export_check fails otherwise.
- Notes placed by hand with long crossing leaders; qa_text only tested text/text. FIX: annotate.Annotator (collision-free routing) + qa_text leader/leader, leader/text, min size.
- .pat suspected corrupt (';' in description = comment, LF endings, no final newline). FIX: regenerated CRLF ASCII, pat_check.py. UNTESTED in the user's CAD.
- Evals/assets were stale and had no hatch-library step. FIX: intake asks which hatch library; asset_lib.py; evals rewritten.
- One sheet was A0 while the others were A2. FIX: one paper size per set, enforced.
- Dimension text on hatch / over member lines: put dimensions outside the figure; tenon sizes go in notes.
- A leader anchor inside another object's text box can never be placed: move the anchor, do not widen the region.

- 2026-11-17 dashed lines exported as hundreds of separate segments (sheetlib expand_dash) -> Affinity unusable. Rule: one path + dash attribute, in SVG/PDF/PPTX.
- Main figure was an analysis screenshot without scale -> every view carries a scale; orientation by content; analysis images only when asked.
- Title block rebuilt by importing a DWG through the Rhino MCP (hangs) -> copy it as vector from the user's reference PDF.
- Boxed cards / gridded tables / calculation numbers on an architecture sheet -> no card boxes, open tables only, calculations only when the brief asks; show what exists, its form, the load path direction, open questions for the engineer.
- Crowded section: leaders crossing, reinforcement drawn at 1:50 as blobs, explanatory text on dimension chains -> section-playbook.md section 7; look at the PNG against it before finishing.
- 2026-12-01 qa_text passed even though two schedule blocks touched with zero gap (only bbox overlap was checked) -> annotation scheduler must assert gap between blocks (title + n rows), and always inspect the PNG.
- Leftovers in a project folder (an old kop script) taken as the kop because intake was skipped -> intake always runs; kop from the source named for this job. Themed raster pasted as islands on another ground -> one uniform ground. One weight for every cut -> weight by real member thickness.

## Failure log (2026-12 — studio & multi-sheet sets)
- **Perspective on scaled views:** Any drawing carrying a metric scale must use orthogonal projection; perspective cuts are NTS illustrations only.
- **Vertical plans on landscape sheets:** When a long plan runs vertically on a landscape sheet, keep legends, room lists, north arrows, and checkerboard scale bars upright; only rotate the side title strip if the sheet standard specifies it.
- **Literal `GUESS` on final sheets:** Keep `GUESS` in specs and handoff reports; display measured values or neutral `assumed` labels on final sheets.
- **Tag/label collisions with geometry:** Collision checks must test against cut walls, furniture, and site boundary lines, not only other text; move tags for tiny rooms outside with straight leaders.
- **Sheet numbering & cross-reference drift:** After splitting or reordering sheets, scan all title blocks, TOC entries, and detail callout bubbles against the exported PDF.
- **Visual hierarchy & grounded entourage:** Bake hierarchy into the builder (subject brightest, muted surrounding context behind subject, tiered entourage opacity, sky/ground context on elevations/sections, and figure/plant feet sampled on the actual ground line).
- **Uniform scale & symbols across a set:** Use one shared helper for north arrows and scale bars across all sheets; split a sheet rather than deviating from the drawing-type scale.

## Maintenance
Before committing a change to this skill: `python scripts/skill_lint.py [--deny <word> ...]` must PASS (no machine paths, no project names you pass with --deny). Project context and past-job choices live in the user's memory, history in LESSONS.md.
