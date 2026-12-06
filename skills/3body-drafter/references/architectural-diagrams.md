# ARCHITECTURAL DOMAIN — presentation drawings and diagrams (drafter, domain 1)
The drafter has two domains: **A. Architectural** (this file: communicating to people who do not know the subject) and **T. Technical** (ISO construction details, SKILL.md + detail-recipes.md). Choose the domain at intake. Look (ground, palette, raster share, annotation mode) is a job parameter from intake (SKILL.md 1d); this file holds only what holds for every look.

## Scope of architectural drawings (all must be producible)
Site plan / block plan, floor plans (per floor, support/frame plan, roof plan), elevations, sections (cross/longitudinal, sectional perspective), axonometric/isometric, **layered exploded axonometric**, anatomical axo (one system per panel), diagrams (circulation, program, structure, load, ventilation, sun), brief details, inventory tables, hierarchies, hatch legends, perspective/render as a complement.

## Communication principles (for lay readers)
1. **One sheet = one question**: "what structures are there?", "what is the shape?", "where does the load go?". The sheet title is a question or a statement of its answer.
2. Clear reading order: large -> small. Main drawing (exploded axo, 55-65% of the area), then numbered callouts, then notes. Numbers 1..n follow the load path or the layers top -> bottom.
3. Each component: NAME (plain language) + small technical code + one-sentence FUNCTION + SIZE. Example: "EDGE COLUMN C-1 400 X 400 — CARRIES THE ROOF BEAM".
4. Tell the load path **step by step** (1 roof receives load -> 2 ... -> n ground) in plain language with numbers; arrows follow the same path as the numbers.
5. Every symbol has a legend. Every assumed number is marked (G).
6. Show relationships, not lists: dashed axis lines connect the same component across layers (beam -> column -> footing).

## Visual style (consistent)
- Raster share is a look parameter. Whatever the share, a raster view shows the same geometry, scale logic and labels as the measured drawings; no decorative image that disagrees with them.
- ONE palette per sheet set (the one chosen at intake): one ground, one ink, at most one accent with a single meaning, named in the legend. No new colours per sheet.
- ONE uniform ground over the whole drawing area. Never paste views on panels of another ground ('islands'): a raster's own background equals the sheet ground (capture it with the background, store it lossless). The title block keeps its own ground.
- Ink contrasts with the ground (dark ground -> light ink); the accent stays legible on that ground.
- One font family; line weights per class (SKILL.md, standard.json), scaled with the paper.
- **Dashed line = ONE whole path with a dash attribute (stroke-dasharray / dash style).** It is FORBIDDEN to break it into small segments (Affinity/Illustrator turn it into hundreds of objects). Check: the number of dashed line paths = the number of lines, not the number of dashes.

## Draw diagrams correctly
- Force arrows: gravity = heaviest solid arrow, downward; reaction = hollow arrow, upward; lateral/thrust/tension = the accent (double arrow for lateral). One meaning per arrow style, each in the legend. Arrow length ~ force magnitude (stated scale) or the written value.
- Leader: slanted -> horizontal reference line -> text above the line; does not cross other leaders/text/axes; text does not leave the frame (test with text bounding boxes).
- Scale ALWAYS: the text "SCALE 1:xxx" + a graduated scale bar (0/2/4/6/8 m) whose length is correct on paper. A sheet with several scales writes the scale under each drawing.
- Exploded axo: equal spacing between layers; layer order top -> bottom = roof, floor structure, verticals, foundation; unbroken vertical axis line; painter's algorithm for surfaces.
- **FORBIDDEN 'AI' look: card boxes, gridded tables, boxes holding text, flow boxes.** Put information ON the drawing through numbered leaders/tags, or as an open text column (bold heading + thin line below). A flow = numbered circles on one line + arrows. A hierarchy = a numbered list + a vertical line. A table only when the data is truly rows and columns, and make it OPEN: no outer frame, no vertical lines, no color fill; only a top line, a line under the header, and a bottom line.
- **No engineering calculations on architectural sheets unless the brief asks** (force values, formulas, analysis-software output, code load tables). That is the field of civil engineering. Show: what exists (from the model), the form, sizes from the model, the direction of the force path, and open QUESTIONS for the civil engineer. Every line/number must be defensible from the model; write hypotheses as conjecture.

## Size and orientation (by context)
- Default **A2**; A3/A1 allowed. Orientation per sheet: **landscape** for long plans/sections + tables; **portrait** for tall exploded axo. Choose from the content ratio, not habit.
- Write all geometry in paper mm from parameters (width, height, margin); compute the layout from those parameters, not fixed numbers, so portrait/landscape and A1-A3 only need a parameter change.
- **Title block**: the one the user supplies for this job, copied 1:1 as vector from their reference (PDF preferred; DWG import through the Rhino MCP hangs). Keep its fields; follow its own portrait/landscape variants.

## Checklist before sending
Scale present and correct; dashes whole; text does not overlap / leave the frame; raster views agree with the measured drawings; one uniform ground; legend complete; one palette; PDF text = text; PPTX shapes native; the sheet answers one question and a lay person can read it without a verbal explanation.

- Presentation sections: see section-playbook.md
