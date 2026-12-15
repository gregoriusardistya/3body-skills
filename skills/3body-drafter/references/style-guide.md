# Drawing grammar shared by good working drawings (look-independent; the look is chosen per job)
## Drawing grammar
1. Cut profile = heaviest line; everything else steps down (cut > edge beyond > hatch/dim/leader). Hatch is always lighter than the outline.
2. One sans-serif family (Arial/Helvetica metric; kit uses LiberationSans). Sentence case in DETAIL/German style, CAPS in US/NZ working drawings. Max 2 sizes of text + one bold for titles.
3. Dimensions: oblique tick terminators, chains stacked outside the drawing, extension lines with small gap; levels as filled triangle + elevation.
4. Whitespace: drawing 50-65% of sheet; notes in a column, never over the section.
## Two annotation modes (ask at intake)
- NOTES: inclined leader -> horizontal reference line -> text above line. For working/construction detail (`note()`). Default for `sheet_composition.working`.
- TAGS: numbered circle + key list/legend. For presentation, axonometric, exploded views (`tag()`+`key_notes()`). Default for `sheet_composition.presentation`.
## Sheet composition modes (`standard.json` `sheet_composition`)
- **Working grid (ISO 9431):** drawing space left, aligned notes/legend right, title block bottom-right; keep 40–72% drawing coverage (`35–50%` clear negative space for dimension strings and callouts). Plans keep North consistently up; align multi-story plans vertically/horizontally (`Ching 2010 Ch.12 p.390`).
- **Presentation grid (Poulin / Ching Ch.11–12):** modular grid with horizontal flowlines and consistent gutters; read left-to-right, top-to-bottom from small-scale/general to large-scale/specific (`site -> plan -> section -> elevation -> diagram -> detail -> axo/perspective`). Avoid equal 50/50 splits; place the anchor view off-center in the middle-third or lower-left for grounding (`spacing_factor: 1.25`).
## Functional accent (off by default)
Layers X-ACC-WATER/VAPOR/AIR (blue/magenta/green) for weatherline tracing - enable ONLY if the user says so at intake.
## Sheet layout recipe (A2 detail, 1:10)
Top-left: detail title block (number, title, scale). Centre-left: drawing. Right column: general notes, hatch legend. Bottom-left: scale bar. Bottom-right: ISO 7200 title block. Key plan thumbnail top-right when the detail belongs to a larger section.
