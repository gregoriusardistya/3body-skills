# ARCHITECTURAL DOMAIN — presentation drawings and diagrams (drafter, domain 1)
The drafter has two domains: **A. Architectural** (this file: communicating to people who do not know the subject) and **T. Technical** (ISO construction details, SKILL.md + detail-recipes.md). Choose the domain at intake. Owner preferences: `P:\3°BODY\1ST BODY\memori\preferensi\PREFERENSI.md`.

## Scope of architectural drawings (all must be producible)
Site plan / block plan, floor plans (per floor, support/frame plan, roof plan), elevations, sections (cross/longitudinal, sectional perspective), axonometric/isometric, **layered exploded axonometric**, anatomical axo (one system per panel), diagrams (circulation, program, structure, load, ventilation, sun), brief details, inventory tables, hierarchies, hatch legends, perspective/render as a complement.

## Communication principles (for lay readers)
1. **One sheet = one question**: "what structures are there?", "what is the shape?", "where does the load go?". The sheet title is a question or a statement of its answer.
2. Clear reading order: large -> small. Main drawing (exploded axo, 55-65% of the area), then numbered callouts, then notes. Numbers 1..n follow the load path or the layers top -> bottom.
3. Each component: NAME (plain language) + small technical code + one-sentence FUNCTION + SIZE. Example: "EDGE COLUMN C-E 0.85-1.22 x 1.17 M — HOLDS UP THE ROOF LEG".
4. Tell the load path **step by step** (1 roof receives load -> 2 ... -> n ground) in plain language with numbers; arrows follow the same path as the numbers.
5. Every symbol has a legend. Every assumed number is marked (G).
6. Show relationships, not lists: dashed axis lines connect the same component across layers (roof leg -> column -> pedestal).

## Visual style (consistent)
- **Line drawing dominates.** Raster/screenshot/render is only a small complement (<=15% of the area), not the main image.
- Fixed palette per sheet set: monochrome black/gray + ONE accent (red #C0392B only for lateral/tension loads; blue #1F4E79 for the selected path). Do not add colors per sheet.
- One font family; line weight per class (structure edge 0.35, axis/dash 0.18, thin 0.13, frame 0.7 mm at A3; scale with the paper).
- White background (or a uniform very light gray). Standard project title block on every sheet.
- **Dashed line = ONE whole path with a dash attribute (stroke-dasharray / dash style).** It is FORBIDDEN to break it into small segments (Affinity/Illustrator turn it into hundreds of objects). Check: the number of dashed line paths = the number of lines, not the number of dashes.

## Draw diagrams correctly
- Force arrows: gravity = thick black downward; reaction = hollow upward; lateral = double red horizontal; thrust/tension = red. Arrow length ~ force magnitude (stated scale) or the written value.
- Leader: slanted -> horizontal reference line -> text above the line; does not cross other leaders/text/axes; text does not leave the frame (test with text bounding boxes).
- Scale ALWAYS: the text "SCALE 1:xxx" + a graduated scale bar (0/2/4/6/8 m) whose length is correct on paper. A sheet with several scales writes the scale under each drawing.
- Exploded axo: equal spacing between layers; layer order top -> bottom = roof, floor structure, verticals, foundation; unbroken vertical axis line; painter's algorithm for surfaces.
- **FORBIDDEN 'AI' look: card boxes, gridded tables, boxes holding text, flow boxes.** Put information ON the drawing through numbered leaders/tags, or as an open text column (bold heading + thin line below). A flow = numbered circles on one line + arrows. A hierarchy = a numbered list + a vertical line. A table only when the data is truly rows and columns, and make it OPEN: no outer frame, no vertical lines, no color fill; only a top line, a line under the header, and a bottom line.
- **Do not show engineering calculations** (kN, kPa, formulas, Karamba/SAP results, SNI load tables) on architectural sheets. That is the field of civil engineering. Show: what exists (from the model), the form, sizes from the model, the direction of the force path, and open QUESTIONS for the civil engineer. Every line/number must be defensible from the model; write hypotheses as conjecture.

## Size and orientation (by context)
- Default **A2**; A3/A1 allowed. Orientation per sheet: **landscape** for long plans/sections + tables; **portrait** for tall exploded axo. Choose from the content ratio, not habit.
- Write all geometry in paper mm from parameters (width, height, margin); compute the layout from those parameters, not fixed numbers, so portrait/landscape and A1-A3 only need a parameter change.
- **Title block**: UNPAR/SPA 5 standard (bottom strip). Landscape = full title block. **Portrait = drop the LEGALISASI (endorsement) and SHEET NUMBER columns.** Take the vector title block from the owner's reference PDF (do not import DWG through the Rhino MCP, it hangs).

## Checklist before sending
Scale present and correct; dashes whole; text does not overlap / leave the frame; raster < 15%; legend complete; one palette; PDF text = text; PPTX shapes native; the sheet answers one question and a lay person can read it without a verbal explanation.

- Presentation sections: see section-playbook.md
