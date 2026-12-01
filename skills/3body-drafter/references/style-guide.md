# House style, derived from the 9 reference sheets (`<assets.root>/_dari-plugin/style-refs`, the user's folder). Monochrome default.
## Common DNA (all 9)
1. Cut profile = heaviest line; everything else steps down (cut > edge beyond > hatch/dim/leader). Hatch is always lighter than the outline.
2. One sans-serif family (Arial/Helvetica metric; kit uses LiberationSans). Sentence case in DETAIL/German style, CAPS in US/NZ working drawings. Max 2 sizes of text + one bold for titles.
3. Dimensions: oblique tick terminators, chains stacked outside the drawing, extension lines with small gap; levels as filled triangle + elevation.
4. Whitespace: drawing 50-65% of sheet; notes in a column, never over the section.
## Two annotation modes (ask at intake)
- NOTES (refs 2,4,5,6,8): inclined leader -> horizontal reference line -> text above line. For working/construction detail. `note()`.
- TAGS (refs 1,3,7,9): numbered circle + key list/legend. For presentation, axonometric, exploded views. `tag()`+`key_notes()`.
## Per-reference cues
| Ref | Take from it |
|---|---|
| 1 office facade sheet | photo + key notes + key plan + data block; grid bubbles; alternating scale bar 0/250/500/1000; level markers |
| 2 DETAIL 1:20 | dense layered section, hatch legend, photo beside drawing, dimension chain right |
| 3 axo cut-away | black filled number circles, legend list, cut faces hatched, rest white line art |
| 4 Spanish 1:20 | legend as numbered table; heavy structural cut; thin finishes |
| 5 NZ timber 1:5 | text leaders, flashing callout, sheet-bubble "27/30" cross-ref |
| 6 US head/sill | CAPS annotations, heavy cut lines, detail title: big number + underlined title + SCALE line |
| 7 isometric | single-weight line, numbers only, no hatch |
| 8 CN CAD curtain wall | stacked dimension chains, OUTSIDE/INSIDE labels, structure in solid black |
| 9 AI sill (layout only; its text is garbled - do not copy words) | key-plan thumbnail with cut mark, zoom-circle callouts, barrier lines coloured, arrows for continuity |
## Functional accent (off by default)
Layers X-ACC-WATER/VAPOR/AIR (blue/magenta/green) for weatherline tracing - enable ONLY if the user says so at intake.
## Sheet layout recipe (A2 detail, 1:10)
Top-left: detail title block (number, title, scale). Centre-left: drawing. Right column: general notes, hatch legend. Bottom-left: scale bar. Bottom-right: ISO 7200 title block. Key plan thumbnail top-right when the detail belongs to a larger section.
