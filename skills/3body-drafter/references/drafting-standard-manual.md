# Architectural & Structural Drafting Standard Manual (3BODY LABS)
One manual, nine chapters. Each chapter says WHAT the rule is, WHERE it lives in code, and its status: VERIFIED (checked against a primary source this project), OFFICE (house rule, not a standard), UNVERIFIED (from memory, confirm before citing).

## 0. Standards map (what is authoritative for what)
| Need | Source | Status |
|---|---|---|
| Presentation of construction drawings (general arrangement, assembly; mainly building) | ISO 7519:2025 (3rd ed., Feb 2025) | VERIFIED exists; clause content NOT read |
| Layer naming | ISO 13567-1:2017 (+ part 2 codes). US: NCS V7 = AIA CAD Layer Guidelines + CSI UDS | VERIFIED exist. My A-* layer names follow AIA style, they are NOT ISO 13567 codes |
| Sheet organisation (drawing space + text space, title block) | ISO 9431:1990 (stage 90.93, under review) | VERIFIED |
| Reusable CAD/BIM objects and graphical symbols | ISO 22014:2024 (replaces BS 8541) | VERIFIED |
| Margins/frame | ISO 5457 (20 left incl. frame, 10 others) | VERIFIED earlier |
| Lettering | ISO 3098 | VERIFIED earlier |
| Line widths / types | ISO 128-20 withdrawn; ISO 128-2 named as successor | partly UNVERIFIED |
| Indonesia | SNI via BSN (structural: SNI 7973 timber, SNI 2847 concrete, etc.) | ISO is NOT automatically SNI; contracts/permits decide |
Rule: never write "per ISO xxx clause n" in a drawing note unless the clause was read.

## 1. Drawing administration
Sheet numbers S-01..S-0n, "n/N" in the title block, one status (DRAFT), revision + date, drawn-by, owner. One PDF per set. Code: dxfkit.title_block, sheetset. Rule: every sheet of a set has the SAME paper size (export_check.py fails otherwise).

## 2. Sheet layout system (ISO 9431 & editorial composition)
Two distinct composition modes in `standard.json` (`sheet_composition`):
- **Working (`working`):** ISO 9431 fixed coordination grid — drawing space left, text/legend/north/key-plan column right, title block bottom-right (width 170 mm, min 100). Align multi-story plans vertically/horizontally with North consistently up, and project sections/elevations from plan (`VERIFIED: Ching Design Drawing 2010 Ch.12 p.390`). Target 40–72% drawing coverage inside live margins (`35-50%` clear negative space for 3-tier exterior dimensions and aligned note columns, `VERIFIED: Wakita & Bakhoum 2023 Ch.6, Ch.12`).
- **Presentation (`presentation`):** Modular editorial grid using horizontal flowlines and consistent gutters/alleys (`VERIFIED: Poulin Design Layout Ch.2 p.74-83`). Read left-to-right, top-to-bottom from small-scale/general to large-scale/specific (`site -> plan -> section -> elevation -> diagram -> detail -> axo/perspective`, `VERIFIED: Ching 2010 Ch.12 p.389`). Avoid splitting the sheet into equal 50/50 halves; anchor key drawings off-center in the middle-third or lower-left for stability (`VERIFIED: Ching 2010 Ch.11 p.352-353; Poulin Ch.4-5 p.194-232`).
Margins profile OFFICE 20/40/10/10 or ISO 20/10/10/10; user kop wins. Scale from the ISO 5455 series (1:1 1:2 1:5 1:10 1:20 1:50 1:100 1:200); a fit-scale helper picks the largest that fits. Details that need notes on both sides get ONE detail per sheet at the largest fitting scale.

## 3. Graphic hierarchy, alphabet of lines & poché  - code: scripts/lineweights.py, dxfkit.py
Source: `VERIFIED` Ching *Design Drawing* (2010) Ch.6 p.158-189 + `VERIFIED` Wakita & Bakhoum (2023) Ch.2, 6, 8, 9 + ISO 128-23 series `0.13 0.18 0.25 0.35 0.5 0.7 1.0 1.4 2.0`.
1. **Cut / Ground / Border (`extra_wide`):** vertical/horizontal cut profiles (`A-STRC-CONC`), grade/ground lines (`A-STRC-GROUND`), cutting-plane traces (`A-ANNO-CUT`, `PHANTOM`), and frame.
2. **Visible Planar Edges (`wide`):** sill/counter/frame edges (`A-STRC-EDGE`), foreground silhouette (`A-STRC-SIL`). Nearer = heavier, farther = lighter (3 depth tiers, floor `0.13 mm`).
3. **Hidden / Overhead / Center / Annotation (`narrow`):** elements above the plan cut plane or concealed bracing (`A-HIDD-OVERHEAD`, `DASHED`), structural axes (`A-GRID`, `CENTER`), dimensions (`A-ANNO-DIM`), leaders (`A-ANNO-LEAD`), and break lines (`A-ANNO-BREAK`).
4. **Surface / Hatch (`narrow` / lightest):** floor textures and section fills (`A-HATCH`), always lighter than boundary cuts.
**Poché rule (`VERIFIED: Ching 2010 Ch.6 p.160,185; LTL Manual of Section 2016 p.6-11`):** blacken/darken cut solids at small scales (`<= 1:100`) for figure-ground punch; at large scales (`>= 1:50`), replace heavy solid black with middle-gray tone or layer-specific material hatching (`A-HATCH`).
Adaptive rules: A base follows paper (A0 0.7, A1 0.5, A2/A3 0.35, A4 0.25) and drawing kind; B a line is at most 15% of the member's paper width (a 60 mm rafter at 1:50 = 1.2 mm paper -> max 0.18); C depth tiers in axo/iso/plan.
Weights are written per ENTITY (dxf lineweight), layers only carry the default. Exporters must honour entity weights (`export_sheet.py` does).
Iso/axo: classes outline / sil / crease / grain from `solid3d.render_classed` (silhouette via union boundary, member outline, interior crease).

## 3B. Scale-Appropriate LoD & Working vs Presentation Content (`scale_lod`, `drawing_checklists`)
Source: `VERIFIED` Farrelly *Representational Techniques* (2008) p.36-66 + Wakita & Bakhoum (2023) Ch.4-9, 12.
- **Scale drives content (`scale_lod`):** Urban/site (`1:500-1:200`) shows footprints, contours, boundaries, setbacks, and omits interior partitions/hardware. Building general (`1:100`) shows structure, grid, partitions, door swings, ground line. Detailed building (`1:50`) adds wall thickness, 3-tier exterior dimensions, furniture, and overhead dashed lines. Assembly/detail (`1:20-1:1`) adds full material layers, fixings, membranes, break lines, and margin keynotes.
- **Elevations in working/CD vs presentation (`VERIFIED: Wakita Ch.9`):** CD elevations MUST strip cast shadows, trees, cars, bushes, flowers, and people; reserve those for presentation drawings. Floor plans in CD require 3 parallel exterior dimension tiers (`1` openings/partitions, `2` structural walls, `3` overall/grid).

## 4. Typography and language
Capitals, the font in style.font (default LiberationSans) embedded as subset TrueType in the PDF; heights 2.5 (notes) 3.5 (headings small) 5-7 (titles); never below 2.5 mm paper. One language per sheet. Note grammar COMPONENT > MATERIAL > DIMENSION > CONNECTION > REFERENCE (language-standard.md).

## 5. Material representation  - code: hatches.py, assets/hatch/3body-sni.pat, assets/library/library.json
Hatch lines are narrow (0.13), 45 degree family, adjacent materials alternate direction, hatch never under text, legend mandatory, meaning stated on the sheet (ISO 128-3 cl.7 convention; ISO has no per-material patterns). Vector fills are deterministic in every viewer. A .pat file is offered for CAD; validate with pat_check.py. INTAKE MUST ASK which hatch library the user wants (own .pat/.dxf, skill core, or none) and resolve through asset_lib.py.

## 6. Dimensioning and symbols  - code: annotate.py, dxfkit.dim_*
ISO 129-1 oblique ticks, narrow lines, text above the line. Notes: leader = anchor -> 60 degree dogleg -> horizontal run -> shelf with text on it; dot on a surface, arrow on an edge. Level marker: line from the object edge into clear space, filled triangle, text above. Grid bubble d=9 mm at the end of the grid line. Detail callout: split circle (number over sheet). Section mark: heavy ends, chain line, arrows toward the view. Leaders never cross each other, never cross text, never run along grid/dimension lines (annotate.Annotator proves it; qa_text.py re-checks).

## 7. CAD and BIM library  - code: asset_lib.py
Two roots with one manifest schema: bundled core (assets/library) and the user's shared library (profile key assets_root or env 3BODY_ASSETS). Slots: hatch, pattern_file, tree, shrub, figure, texture, haze, shadow, lineart, symbol, kop. Vector assets 1:1 mm on A-* layers; raster only for texture/haze/shadow. ISO 22014:2024 is the reference for object/symbol libraries. Never invent an asset; if none resolves, ask (asset_lib.ask_user_text).

## 8. Detail documentation
Required elements per detail: cut profile heavy, beyond-cut thin, fixings, break lines via member_break, axis, dimensions outside the figure, notes by grammar, key plan, legend, GUESS flags. See detail-recipes.md.

## 9. Quality control  - code: verify_dxf, qa_text, export_check, pat_check, mesh_check
Gate order: verify_dxf -> qa_text (text/text, line/text, leader/leader, leader/text, text >= 2.5 mm) -> export_check (same paper size on all pages, embedded fonts, text render mode, ISO widths, >= 3 distinct widths, not too many >= 1.0 mm strokes, stacking order, layer groups) -> pat_check -> LOOK at renders. Max 3 revision cycles per failing criterion. Checks prove structure; they do NOT prove the drawing is good or that a CAD app opens the .pat: that needs the user's eyes.
