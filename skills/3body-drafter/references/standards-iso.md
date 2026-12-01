# International drafting standards used (status: V = web-verified this project, K = from knowledge, VERIFY before citing on a sheet)
| Topic | Standard | Rule applied in dxfkit | Status |
|---|---|---|---|
| Basic line conventions, widths 0.13/0.18/0.25/0.35/0.5/0.7/1.0/1.4/2.0, ratio sqrt2 | ISO 128-20 | width ladder | V |
| Lines on construction drawings: narrow/wide/extra-wide = 1:2:4; groups 0.13/0.25/0.5, 0.18/0.35/0.7, 0.25/0.5/1.0 | ISO 128-23 | A4 0.13 group, A3 0.18, A2 0.25, A1/A0 0.35 (0.35/0.7/1.4) | V (group-to-sheet pairing = our choice, K) |
| Narrow continuous: hatching, boundaries of different materials, grid/short centrelines, dimension & leader lines | ISO 128-23 / 128-22 | A-HATCH, A-ANNO-* narrow | V |
| Extra-wide: outline of cut primary elements; wide: secondary/finishes & rebar | ISO 128-23 | A-STRC-CONC extra-wide | V |
| Leaders & reference lines (dot on surface, arrow on edge) | ISO 128-22 | note() | V |
| Hatching in sections: thin lines, preferably 45 deg, adjacent parts differ in direction/spacing, large areas hatched only along contour, hatch interrupted for text/dimensions, thin sections solid black, meaning explained on drawing | ISO 128-3:2020 cl.7 (replaced 128-40/44/50); ISO 4069 for building | hatch_fill, hatch_legend, 'solid' | V |
| Views, sections, cuts on construction drawings | ISO 128-33 | section naming, cut line | V (title) |
| Projection methods in building drawings (axonometric, oblique) | ISO 128-43 | axon.py | V (title) |
| Sheet sizes A-series; border 20 mm left, 10 mm others; frame 0.7; centring marks | ISO 5457 / ISO 216 | Sheet, frame | V |
| Title block data fields; status where it can't be missed | ISO 7200 | title_block | V |
| Scales 1:1 1:2 1:5 1:10 1:20 1:50 1:100 1:200 | ISO 5455 | SC param | K |
| Text height 2.5 3.5 5 7 10 mm, lettering | ISO 3098 | TXT dict, verify_dxf >=1.75 mm hard floor | K |
| Dimensioning, oblique-stroke allowed for building | ISO 129-1 | dim_override | K |
| Reinforcement representation | ISO 3766 | rebar at true width + dots | K |
| Modular grids; construction sheet spaces | ISO 8560 / ISO 9431 | grid_bubble | K |
Hatch meaning is NOT universal: ISO 4069 prescribes simple hatching, not per-material. We use DETAIL/Neufert-style material conventions AND always print a hatch legend (hatch_legend).
Local code (Indonesia): SNI 2847:2019 cover/detailing for concrete, SNI 1727 loads: cite when a number is a code value; otherwise label GUESS.
