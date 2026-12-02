# ARCHITECTURAL SECTION PLAYBOOK (domain A) — mandatory reading before drawing presentation sections/elevations/axo
Compiled 2026-11-19 from the owner's 5 precedents (Scottish technical detail 1:10, Brighton Road section, gray Korean competition board, Spanish facade 1:20, tree wall section 1:120) + real failures in a course project. Old failures: schematic drawings from simple JSON, flat, without context.

## 1. What the precedents do (analysis result)
| Precedent | Composition | Line hierarchy | Content (elements) | Annotation |
|---|---|---|---|---|
| R1 Scottish detail | one drawing left-center, italic legend bottom-left, reference numbers on the right edge, title+scale bottom-right | cut = thick outline; material layers = symbols (wavy insulation, stone, dotted concrete + triangles); the rest thin | complete material build-up with sizes | numbered callouts + material list "mm thick + material" |
| R2 Brighton Road | giant section fills the sheet; street, neighbors, sky on the left; cut interior on the right | floor/wall cut thickest with fill (insulation, dotted concrete); room contents 0.18-0.25; people/furniture/plants fine; **sky = dense -> sparse horizontal lines (gradation from lines)** | 4 floors of activity (workshop, kitchen, terrace), furniture, wall tools, people at activity, car, gravel ground | small labels with dotted leaders, level marks FFL/FSL/USL with triangle markers, slopes, thicknesses |
| R3 Korean board | A1 board: gray photo on top, program diagram, **large section on a gray context photo background** + two small sections + 3 plans | solid black cut (poché), building white/light gray, mid-gray background -> building "comes out" of the background | ground contour, trees, surrounding buildings as silhouettes, gray-toned interior | long text in the right column, elevation markers on the edge, system axonometric diagram on the left |
| R4 Spanish facade | wall section 1:20; label column on the left; pale interior | thick dotted concrete cut; other lines light gray; black ink only for the cut | **pale yellow** room, people, furniture, curtains, trees | small bold capital labels + notes, very thin horizontal leaders to the element |
| R5 tree wall section | pastel-colored 1:120 section | thick dark cut; interior given a **gray shadow**; soft-colored trees cover | large layered tree, birds, people, potted plants, dashed sight lines | small text on the right + thin leaders, scale+title bottom-right |

## 2. Principles COMMON to all precedents (absolute)
1. **A real cut from the model, not an illustration.** Every cut line must follow the model geometry (Rhino); wall/slab/shell thickness matches the model.
2. **4-class line weight hierarchy** (A2, 1:100-1:200): cut 0.50-0.70 mm (+ black poché/material fill) > ground profile 0.50 > edges behind the cut 0.13-0.18 > furniture/people/plants 0.09-0.13 > hatch/texture 0.06-0.09. Cut:behind ratio >= 4:1. This contrast is what keeps the drawing from being flat.
3. **Tonal gradation** (not one flat gray): farther = lighter, nearer = darker; sides facing the light lighter (simple Lambert); cast shadows as transparent areas; sky/background gradation (dense->sparse lines or 5-15% tint); floor reflects. Without this = "flat".
4. **Context**: ground + contour/road lines, surrounding buildings/trees (silhouettes), sky, vegetation, and **people at activity** (1.7 m tall at scale) — not just standing.
5. **Room contents**: main furniture/fittings (congregation benches, altar, pulpit, mezzanine), lighting (dashed light cones), wind/ventilation direction, acoustics. A room without contents = a diagram, not a section.
6. **Hierarchical annotation**: drawing title + scale + scale bar; level marks with triangle at the edge (±0.00 etc.); dimension chain; numbered callouts + notes column; thin horizontal/45° leaders; lowercase text >= 2.5 mm on paper; one language.
7. **Sheet composition**: one dominant section 55-70% of the area, a secondary second section, small analytic diagrams (load, light, wind, acoustics), callout details, title/scale at bottom-right, standard title block. Plenty of controlled white space.
8. **Accuracy**: stated scale = scale used; all levels from the model; entourage correctly sized; hypotheses written as "presumed".

## 3. Tools needed (and status)
- Rhino (+RhinoCommon via run_python): plane cuts (`Intersection.BrepPlane/MeshPlane`), export of planes behind the cut -> `rhino_cut.py` (STRUKTUR/). `HiddenLineDrawing.Compute` fails through pythonnet on this machine; use our own painter. Make2D through the command may still be tried.
- Python: sheetlib/pdfdraw (vector PDF, whole dashes), fitz, numpy; entourage module (people, trees, furniture) = **our own vector library**; no ready-made asset library yet (Wikimedia downloads blocked with 429).
- Image editor (Affinity/Photoshop): smooth gradation, shadows, gray photo background, AI atmosphere render — **I have no image generator**; hand it to the owner, the sheet must provide layers and tidy slots.
- Value scale: Karamba/GH for color maps only when requested (analysis, not a section).

## 4. Steps (in order, do not skip)
S0 Brief & criteria (read the task: at least 2 sections, scale, levels, structure, people, annotation, light/air/acoustics).
S1 Choose the cut planes that EXPLAIN the building (the axis with the most features: roof folds, spaces of different height, basement). Mark them on the key plan.
S2 Cut from Rhino: cut per layer + the plane behind (rhino_cut.py). Check with a quick plot before drawing.
S3 Element classes: separate cut / behind / ground / glass / furniture. Set the weight and tone of each class (section 2).
S4 Drawing order: background (sky/ground) -> planes behind far->near with Lambert tone + depth -> rear furniture -> cut (poché + material) -> entourage -> shadow -> annotation.
S5 Analytic overlay: load-transfer arrows, light, ventilation, acoustics (single accent color; whole dashes).
S6 Annotation: levels, dimensions, callouts, notes column.
S7 Sheet: layout, title block, scale, title. QA check (section 5).
S8 Look at the PNG and critique against the 5 precedents (hierarchy, gradation, context, room contents, annotation) before declaring done. Max 3 fix cycles, each naming specific failures.

## 5. Absolute section checklist
[ ] cut from the model (not schematic) [ ] 4 line-weight classes, cut >= 4x behind [ ] tonal gradation (depth + light direction + sky/background) [ ] poché/material on the cut [ ] ground/contour + context [ ] people at activity + main furniture [ ] levels ±0.00, ceiling, highest point, foundation base [ ] load/light/air/acoustic arrows [ ] structure callouts + design rationale [ ] scale + scale bar [ ] whole dashes [ ] raster < 15% [ ] text >= 2.5 mm not over the drawing [ ] hypotheses marked "presumed"
## 6. Limits that must be stated honestly
AI renders/photos, photographic entourage, and studio-quality smooth gradation need Affinity/Photoshop/an AI image tool; this skill prepares accurate vector lines + graded tone + layers, and does not replace those.

## 7. Editorial "technical detail" style (owner direction 2026-12-01; standard for principle sections and technical details)
- Open white paper: no frame, no sidebar, no boxed title block. Minimal title at bottom-right (drawing name, SCALE @ paper, number/rev/sheet, project title, owner, status). Standard title block only when requested.
- Monochrome. Thick black cut, light gray hatching; direction arrows = fine dashed lines with open heads. No red circles, no red arrows.
- ONE annotation column at the side: small numbers without boxes (01-07), straight horizontal leaders ending in a tick, italic serif schedule with loose spacing. One assembly = one number with a list of layers top to bottom. Leaders never cross.
- Annotation speaks for itself: no explanatory text on dimension chains (e.g. "SPAN BETWEEN AXES ..."), no notes repeating the drawing.
- Honest scale: at 1:50 reinforcement is NOT drawn; reinforcement goes on the 1:20/1:10 detail sheet and is referenced from the schedule ("detail D1, sheet 02").
- Textured hatching: irregular gravel/earth strokes, open concrete aggregate triangles, fine-line grass. Not a mechanical diamond pattern or flat gray boxes.
- Each reinforcement leader points to a bar that actually exists; areas without reinforcement in the model are stated plainly.
- Affinity: import SVG (not DXF); italic/bold are only read when the font-family uses the PostScript name (Garamond-Italic, Garamond-Bold); font-style/weight are ignored.
