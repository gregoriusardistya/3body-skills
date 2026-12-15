---
name: 3body-drafter
description: "Produce ISO-style architectural/construction drawings (denah, tampak, potongan, detail, principle section, isometri/aksonometri, exploded axo) as categorized DXF polylines, Rhino 8 Model Space + Layout Tabs, and ONE layered PDF (real text, true size) + optional SVG, from a JSON spec, with automatic QA. Use when asked to draw, draft or make a working/detail drawing, lay out sheets in Rhino, or work with its checks and scripts (verify_dxf, qa_text, export_check, dxf_categorize, rhino_sheet, spec.json, kop). Do NOT use for 3D modelling (3body-rhino-gh), structural reasoning (3body-structure-analysis), or cost (3body-cost-estimator)."
---

# 3body-drafter

Goal: reproducible drawings from any model size. Fill `spec.json`, run scripts, fix only what checks name; never invent geometry by hand or overwrite `.3dm`/`.dwg`. Status stays `DRAFT - not verified by engineer`.
Precedence: user instructions and active project sheet standards (e.g., direct Affinity editing, project palette, custom layer names) override default DXF/white-ground rules.
Session start: read `references/standard.json`, `references/qa-checklist.md`, and `references/language-standard.md`.

## Domains (decide at intake)
- **A. Architectural** (presentation, diagrams, exploded axo, plans/sections): read `references/architectural-diagrams.md` and `references/section-playbook.md` first (cut real 3D geometry with graded tone, context, active people, hierarchical annotation).
- **T. Technical** (ISO detail, working drawing): pipeline below.
Both: one paper size per set (`landscape` or `portrait`), uniform scale per drawing type + scale bar, dashed lines as ONE continuous path, raster views aligned with measured drawings. Look (`ground`, palette, accent, frame/`kop`, `notes|tags`) comes from intake or memory; default is white ground, monochrome, line-dominant (always ask frame/`kop`).

## Six Ordered Layers (`references/standard.json`)
Bottom → top: `PAPER` (`01_PAPER` · `A-SHEET*`, `A-TITLE*`) -> `RASTER` (`02_RASTER` · `A-BG*`, `A-RASTER*`) -> `HATCH` (`03_HATCH` · `A-HATCH`) -> `DRAWING` (`04_DRAWING` · `A-STRC*`, `A-FINI*`, `A-MEP*`, `A-VIEW*`, `A-HIDD*`, `A-GRID*`, `X-ACC*`) -> `ANNOTATION` (`05_ANNOTATION` · `A-ANNO-SYMB/DIM/LEAD/TAG/BREAK`) -> `TEXT` (`06_TEXT` · `A-ANNO-TEXT`, real text `>= 2.5 mm`, never outlines).

## Pipeline (fixed order)
1. **INTAKE** (<=4 questions): drawing types, sheets, paper size/orientation, scale; language, palette, frame (`iso5457 | office | none | kop:<path.dxf>`), font (`LiberationSans`); asset library, `OBJ` (default NO), single PDF set; look (`notes|tags`, raster share).
2. **BRIEF:** read `structure_brief.json` (`3body-structure-analysis`) or ask sizes once (track unknowns internally as `GUESS`).
3. **SPEC:** write `spec.json` (`references/spec-schema.md`).
4. **BUILD:** Rhino-native (`3body-rhino-gh` `docstd`/`drawkit`/`notate` into `3BODY::2D::<view>` + Layout Tabs) OR DXF (`scripts/example_section.py`, `detailkit.py`, `hatches.py`, `annotate.py`, `solid3d.py`, `axon.py`, `dxfkit.py`, `lineweights.py`, `asset_lib.py`, `assets_intake.py` -> `scripts/dxf_categorize.py`). Scratch goes to `%TEMP%` only.
5. **CHECK:** `verify_dxf.py f.dxf [--kind <type> --mode working|presentation]` -> `qa_text.py f.dxf` -> `pat_check.py` (if `.pat`) -> `references/detail-recipes.md` -> `mesh_check.py f.obj` (if OBJ).
6. **EXPORT:** `scripts/rhino_sheet.py` into Rhino Layout Tabs, and/or `scripts/export_sheet.py set.pdf s1.dxf ...` (`--svg` for Affinity/Illustrator/Canva; `sheetset.py` enforces uniform size). `export_check.py set.pdf [s.svg]` must PASS. Presentation handoff: `3body-affinity`.
7. **LOOK:** inspect PNG/PDF vs `references/qa-checklist.md` (max 3 fix cycles).
8. **DELIVER:** PDF + categorized DXF (+ Layout Tabs / SVG / OBJ if asked); report assumptions in text.

## Quality & Failure Rules
- Scaled views must be orthogonal; perspective cuts are `NTS` only. Keep uniform scale, north arrow, and scale bar style per drawing type (split sheets rather than shrinking scale).
- Route leaders straight first (45° only to avoid collisions); check collisions against walls, furniture, and boundaries. Never print literal `GUESS` on final sheets.
- On vertical plans in landscape sheets, keep legends, room lists, north arrows, and scale bars upright unless only side titles rotate.
- After adding, splitting, or reordering sheets, verify every title-block number, TOC row, and detail bubble against the exported PDF.
- Scale cut weights by real thickness (`lineweights.cut_weight_for_thickness`, floor `0.13 mm`); `solid3d.render_classed` for iso/axo. Break lines via `Detail.member_break()`, notes via `Annotator`, dimensions outside figures.
- After 3 failed cycles, deliver `DRAFT` with failing checks verbatim. Run `python scripts/skill_lint.py` before committing.
Hands off to: `3body-structure-analysis`, `3body-rhino-gh`, `3body-affinity`, `3body-cost-estimator`. Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-drafter --status ok|partial|failed --outputs <every deliverable>`; scratch goes to a temp folder.
