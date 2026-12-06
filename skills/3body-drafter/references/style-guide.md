# Drawing grammar shared by good working drawings (look-independent; the look is chosen per job)
## Drawing grammar
1. Cut profile = heaviest line; everything else steps down (cut > edge beyond > hatch/dim/leader). Hatch is always lighter than the outline.
2. One sans-serif family (Arial/Helvetica metric; kit uses LiberationSans). Sentence case in DETAIL/German style, CAPS in US/NZ working drawings. Max 2 sizes of text + one bold for titles.
3. Dimensions: oblique tick terminators, chains stacked outside the drawing, extension lines with small gap; levels as filled triangle + elevation.
4. Whitespace: drawing 50-65% of sheet; notes in a column, never over the section.
## Two annotation modes (ask at intake)
- NOTES: inclined leader -> horizontal reference line -> text above line. For working/construction detail. `note()`.
- TAGS: numbered circle + key list/legend. For presentation, axonometric, exploded views. `tag()`+`key_notes()`.
## Functional accent (off by default)
Layers X-ACC-WATER/VAPOR/AIR (blue/magenta/green) for weatherline tracing - enable ONLY if the user says so at intake.
## Sheet layout recipe (A2 detail, 1:10)
Top-left: detail title block (number, title, scale). Centre-left: drawing. Right column: general notes, hatch legend. Bottom-left: scale bar. Bottom-right: ISO 7200 title block. Key plan thumbnail top-right when the detail belongs to a larger section.
