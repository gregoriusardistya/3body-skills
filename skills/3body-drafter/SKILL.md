---
name: 3body-drafter
description: "Produce ISO-style architectural/construction drawings (denah, tampak, potongan, detail, principle section, isometri/aksonometri, exploded axo) as DXF + ONE layered PDF (real text, true size) + optional SVG, from a JSON spec, with automatic QA. Use when asked to draw, draft or make a working/detail drawing, or when working with its checks and scripts (verify_dxf, qa_text, export_check, spec.json, kop, lembar/sheet fix cycles). Do NOT use for 3D modelling (3body-rhino-gh), structural reasoning (3body-structure-analysis), or cost (3body-cost-estimator)."
---

# 3body-drafter

Goal: the same drawing from any model size; only time differs. The model never improvises geometry or layout: it fills a SPEC, runs scripts, reads check output, fixes only what the checks name.
Precedence: the user's explicit instruction > references/standard.json and qa-checklist.md > this file. Never overwrite the user's .3dm/.dwg. Status stays "DRAFT - not verified by engineer"; sizes marked GUESS stay marked.
Session start: read references/standard.json and the Failure log in references/qa-checklist.md; never retype sizes/weights from memory. Language/notes: references/language-standard.md.
Scope: this skill holds only fundamentals that hold on every job (line weights, lettering, notation, dimensions, scale, hatch, layers, export). LOOK is a parameter of the job, never a default to defend: ground/background colour, palette and accent, raster share, frame/kop, annotation mode (notes | tags), any named house style. It comes from the prompt or the user's memory; unanswered -> ask, or use a neutral default (white ground, monochrome, line-dominant) and name it in the reply. No project names, machine paths or past-job choices in this skill.

## Domains (decide at intake)
- A. Arsitektural (presentation, diagram, exploded axo, plans/sections for lay readers): read references/architectural-diagrams.md first; look parameters from intake (d).
- T. Teknikal (ISO construction detail, working drawing): pipeline below.
Both: one paper size and orientation per set, scale written + scale bar, dashed lines = ONE path with a dash attribute, every raster view agrees with the measured drawings it accompanies.

## Pipeline (fixed order)
1. INTAKE (never skipped, also under deadline): ask only what is unanswered. Frame/kop comes from the source the user names for THIS job; files left in a project folder (old kop scripts, past sheets) are not proof. group into ≤4 questions per call: (a) drawing types + sheets + ONE paper size + scale (auto-fit offered); (b) language + monochrome + frame (ALWAYS ask, never default: iso5457 | office | none | kop:<path.dxf>) + font (none named → LiberationSans, say so); (c) hatch/asset library (own .pat/.dxf/folder | skill core | none) + extra outputs (3D OBJ, default NO) + single PDF set (default yes); (d) look: ground colour, palette + accent, raster share, annotation mode (notes | tags), named house style if any. Unanswered → default, except the frame.
2. BRIEF: read structure_brief.json from 3body-structure-analysis if present. Absent → ask for member sizes once; if not given, mark every size GUESS. Dimensions only from the brief; never invent systems.
3. SPEC: write spec.json per references/spec-schema.md.
4. BUILD: copy scripts/example_section.py, edit parameters, run with `--spec spec.json`. Kit: scripts/dxfkit.py, lineweights.py, annotate.py, detailkit.py, hatches.py, solid3d.py, asset_lib.py.
5. CHECK, all PASS, in order: verify_dxf.py f.dxf → qa_text.py f.dxf → pat_check.py (only if a .pat ships) → detail-recipes list (details) → mesh_check.py f.obj (only if OBJ requested).
6. EXPORT: export_sheet.py set.pdf s1.dxf s2.dxf … (ONE PDF; real embedded text in the chosen font; one OCG layer per DXF layer grouped SHEET/TITLE/DRAWING/HATCH/ANNOTATION/DIMENSION/SYMBOL; true A-size; lineweights in mm). `--svg` when the user edits in Affinity/Illustrator/Canva. export_check.py set.pdf [s.svg] must PASS. render() output is for the PNG preview only, never the PDF.
   PRESENTATION: skill 3body-affinity (reads the handoff file written by the drafter; the drafter draws every line, Affinity only arranges).
7. LOOK at the PNG against qa-checklist.md "Visual pass". Max 3 fix cycles; each fixes only the failing check named.
8. DELIVER: PDF set + DXF per sheet (+ SVG/OBJ only if asked). State what is GUESS and what is unchecked.

## Quality rules (details: references/qa-checklist.md)
- Hatch = ISO 128-3 thin 45° family; AR-CONC/ANSI names are CAD convention, not ISO (say so). Concrete = dots + open triangles, never solid; the 45° line family (standard.json concrete_line) only when the user's legend asks for it; the legend names it.
- Break lines only via Detail.member_break() (hatch clipped, thin line past both faces).
- Cut outlines in sections/details scale with the REAL member thickness: wt(m)=min(base+0.6*m, extra-wide), m in metres (A2 base 0.25 -> slab 0.23 m = 0.39 mm, pile cap 1.2 m = 1.0 mm); rebar 0.3, hatch/leader 0.18. Never one weight for all cuts.
- Weights come from lineweights.py: spatial edge > planar corner > surface line, nearer heavier, member cap 15% of paper width, base by paper (A1 0.5). In iso/axo use solid3d.render_classed with per-entity widths. Add fixings, beyond-cut outlines, key plan.
- Notes only through Annotator / Detail.note + place_notes: caps, margin columns, ≥2.5 mm paper, grammar COMPONENT > MATERIAL > DIMENSION > CONNECTION > REFERENCE, one language per sheet. Leaders never cross leaders, text, grid or dimension lines; dimensions outside the figure. Run qa_text.py.
- Set = one paper size, ISO 9431 (drawing space left, text space right); one detail per sheet when notes are needed both sides.
- Title-block scale text equals the size and scale actually used.
- All text on layer A-ANNO-TEXT (dimension values stay in DIMENSION); it stays real text, never outlines. Layers: kop, hatch, drawing, symbol, dimension, text (bottom→top), each separate.
- Hanger rods plumb; no systems the user parked; no invented plinth/basement.

## Failure handling
- Script/check fails: report the command and the last stderr lines, fix only what the check names; do not hand-draw geometry to get around a script.
- After 3 failed fix cycles: stop, deliver the DRAFT with the failing checks listed verbatim.
- Missing dependency or asset library unreadable: say so, fall back to "skill core" hatches and note it in the legend.
Corrections: append to the Failure log in qa-checklist.md and a row in LESSONS.md the same turn; do not grow this file.
Hands off to: 3body-structure-analysis (members/joints), 3body-rhino-gh (model), 3body-cost-estimator (quantities). Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-drafter --status ok|partial|failed --outputs <every deliverable>`; scratch goes to a temp folder, never beside deliverables.

## Potongan presentasi (domain A)
Baca references/section-playbook.md sebelum menggambar potongan: irisan WAJIB dipotong dari model, tone bertingkat, konteks, orang berkegiatan, anotasi berhierarki.
