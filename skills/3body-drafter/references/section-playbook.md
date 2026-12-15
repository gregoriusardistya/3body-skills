# ARCHITECTURAL SECTION PLAYBOOK (domain A) — mandatory reading before drawing presentation sections/elevations/axo
Principles every presentation section shares, distilled from precedent study. Precedent analyses are reference material kept with the user's preferences, not rules here.

## 2. Principles (absolute)
1. **A real cut from the model, not an illustration.** Every cut line must follow the model geometry (Rhino); wall/slab/shell thickness matches the model. Scaled sections must be strictly orthogonal (perspective cuts are NTS illustrations only).
2. **4-class line weight hierarchy** (A2, 1:100-1:200): cut 0.50-0.70 mm (+ black poché/material fill) > ground profile 0.50 > edges behind the cut 0.18-0.25 > furniture/people/plants 0.13-0.18 > hatch/texture 0.13 (floor). Cut:behind ratio >= 4:1. This contrast is what keeps the drawing from being flat.
3. **Tonal gradation** (not one flat gray): farther = lighter, nearer = darker; sides facing the light lighter (simple Lambert); cast shadows as transparent areas; sky/background gradation (dense->sparse lines or 5-15% tint); floor reflects. Without this = "flat".
4. **Context & grounded entourage**: ground + contour/road lines, muted surrounding buildings/trees behind the subject, sky, vegetation, and **people at activity** (1.7 m tall at scale) — not just standing. Sample figure and vegetation bases on the true ground profile `z(x)`, skip items outside the ground extent, and apply tiered opacity (vegetation < people < subject linework) so entourage never competes with the architecture.
5. **Room contents**: main furniture/fittings (seating, fixed fittings, stairs, mezzanine), lighting (dashed light cones), wind/ventilation direction, acoustics. A room without contents = a diagram, not a section.
6. **Hierarchical annotation**: drawing title + scale + scale bar; one consistent level-mark symbol (bubble head or triangle) across the entire sheet set; dimension chain; numbered callouts + notes column; straight-first / 45° leaders; CAPS labels/sentence-case notes >= 2.5 mm on paper; one language.
7. **Sheet composition**: one dominant section 55-70% of the area, a secondary second section, small analytic diagrams (load, light, wind, acoustics), callout details, title/scale at bottom-right, standard title block. Plenty of controlled white space.
8. **Accuracy**: stated scale = scale used; all levels from the model; entourage correctly sized; hypotheses written as "presumed".

## 3. Tools needed (and status)
- Rhino (+RhinoCommon via run_python): plane cuts (`Intersection.BrepPlane/MeshPlane`), export of planes behind the cut -> a cut script. `HiddenLineDrawing.Compute` may fail through pythonnet; fall back to an own painter. Make2D through the command may still be tried.
- Python: sheetlib/pdfdraw (vector PDF, whole dashes), fitz, numpy; entourage module (people, trees, furniture) = **own vector library** or the user's asset library (asset_lib.py).
- Image editor (Affinity/Photoshop): smooth gradation, shadows, gray photo background, AI atmosphere render — **I have no image generator**; hand it to the owner, the sheet must provide layers and tidy slots.
- Analysis colour maps only when requested (analysis, not a section).

## 4. Steps (in order, do not skip)
S0 Brief & criteria (read the task: at least 2 sections, scale, levels, structure, people, annotation, light/air/acoustics).
S1 Choose the cut planes that EXPLAIN the building (the axis with the most features: roof folds, spaces of different height, basement). Mark them on the key plan.
S2 Cut from Rhino: cut per layer + the plane behind (cut script). Check with a quick plot before drawing.
S3 Element classes: separate cut / behind / ground / glass / furniture. Set the weight and tone of each class (section 2).
S4 Drawing order: background (sky/ground) -> planes behind far->near with Lambert tone + depth -> rear furniture -> cut (poché + material) -> entourage -> shadow -> annotation.
S5 Analytic overlay: load-transfer arrows, light, ventilation, acoustics (single accent color; whole dashes).
S6 Annotation: levels, dimensions, callouts, notes column.
S7 Sheet: layout, title block, scale, title. QA check (section 5).
S8 Look at the PNG and critique against section 2 (hierarchy, gradation, context, room contents, annotation) before declaring done. Max 3 fix cycles, each naming specific failures.

## 5. Absolute section checklist
[ ] cut from the model (not schematic) [ ] 4 line-weight classes, cut >= 4x behind [ ] tonal gradation (depth + light direction + sky/background) [ ] poché/material on the cut [ ] ground/contour + context [ ] people at activity + main furniture [ ] levels ±0.00, ceiling, highest point, foundation base [ ] load/light/air/acoustic arrows [ ] structure callouts + design rationale [ ] scale + scale bar [ ] whole dashes [ ] raster agrees with measured drawings [ ] text >= 2.5 mm not over the drawing [ ] hypotheses marked "presumed"
## 6. Limits that must be stated honestly
AI renders/photos, photographic entourage, and studio-quality smooth gradation need Affinity/Photoshop/an AI image tool; this skill prepares accurate vector lines + graded tone + layers, and does not replace those.

## 7. Annotation honesty (absolute)
- Annotation speaks for itself: no explanatory text on dimension chains, no notes repeating the drawing.
- Honest scale: reinforcement is not drawn at 1:50 and smaller; it goes on 1:20/1:10 details referenced from the schedule.
- Every leader points to an element that exists in the model; areas without it are stated plainly.
- Hatch texture follows the material (aggregate, earth, grass strokes), never a mechanical decorative pattern or flat boxes.
- Look (frame or no frame, palette, typeface style, annotation column style) is a job parameter, see SKILL.md intake (d).
