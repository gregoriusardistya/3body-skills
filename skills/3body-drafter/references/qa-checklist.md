# QA checklist (run after every build)
## Automatic (scripts)
verify_dxf.py, qa_text.py, mesh_check.py (only if OBJ asked). Fix only what they print.
## Visual pass (3 questions, answer each in one line)
1. Hierarchy: can I tell cut / beyond / hidden / hatch from 1 m away? (cut >= 2x beyond)
2. Depth: fixings, washers, beyond-cut outlines, key plan, dimension chains on every detail? Compare with `<assets.root>/_dari-plugin/style-refs`.
3. Reading: any note over geometry, any leader crossing a note, any scale text wrong, any member ending without a break/end?
## Break lines (ISO 128-24, thin)
Straight line extending ~3 mm paper past both faces + one Z/zigzag; hatch stops AT the line; member sides end at the line. Round/timber posts may use the S-curve. `Detail.member_break()`.
## Text
Caps, >= 2.5 mm paper (hard floor), notes stacked in margin columns, shoulder leaders at 45/60/90, one leader per note, never through another note.
## Failure log (reprimanded -> permanent)
- 2026-11 concrete drawn wrong (not AR-CONC) -> use dots+triangles.
- 2026-11 detail sheet thin vs reference -> richness checklist above.
- 2026-11 text overlapping geometry/other notes (S-02 D2, D3) -> qa_text.py mandatory.
- 2026-11 wiggle break at column foot, hatch running through it -> member_break().
- 2026-11 OBJ not closed (shared-vertex/winding errors, names with spaces) and produced unasked -> opt-in + mesh_check.py.
- 2026-11 PDFs split per sheet -> sheetset.py, one PDF.
- 2026-11 title block said 1:5 (A1) on an A0 sheet -> derive from sheet, never type it.
- 2026-11 PDF exported via matplotlib: text became curves, no layers, lineweights in points on a page half the real size (A0 sheet came out 594 mm wide; strokes ~2.8x too thin) -> export_sheet.py + export_check.py.
- 2026-11 title block text/lines shared layers with frame and drawing text -> separate A-TITLE*, A-SHEET layers and category groups.
- 2026-11 note text 1.75 mm floor and ad-hoc wording -> floor 2.0, grammar in language-standard.md.
- 2026-11 detail quality varied by session -> detail-recipes.md required-elements gate + standard.json read at session start.
## Model-tier contract
Anything needing judgment lives in the brief/spec; anything deterministic lives in scripts. A Haiku/Gemma/Qwen run differs from Opus only in speed if: spec filled, scripts unchanged, all checks PASS.

## Failure log (margins / kop / stacking)
- Sheet margins: ISO 5457 = 20 left, 10 others. Office profile = 20/40/10/10 (user rule). Always ask: user kop? profile?
- Stacking bottom->top must be kop, hatch, drawing, symbol, dimension, text. export_check.py enforces it in PDF/SVG; DXF uses set_redraw_order.
- Plan at 1:50: thin members (rafter 60 mm = 1.2 mm paper) use narrow outline, else they read as black bars.
- Never claim ISO for the 40 mm bottom margin; label it office rule.

## Failure log (v2, user review of S-01..S-03 renders, 2026-11-10)
- Iso/plan edges all on one extra-wide layer -> black mass, no depth. FIX: lineweights.py policy + render_classed + per-entity widths. Never assign weight by layer alone.
- PDF text drawn with unembedded base-14 Helvetica inside stroke-state blocks -> viewer drew text as solid blocks. FIX: embedded Liberation Sans subset, each text in q..Q with 0 Tr, 0 w. export_check fails otherwise.
- Notes placed by hand with long crossing leaders; qa_text only tested text/text. FIX: annotate.Annotator (collision-free routing) + qa_text leader/leader, leader/text, min size.
- .pat suspected corrupt (';' in description = comment, LF endings, no final newline). FIX: regenerated CRLF ASCII, pat_check.py. UNTESTED in the user's CAD.
- Evals/assets were stale and had no hatch-library step. FIX: intake asks which hatch library; asset_lib.py; evals rewritten.
- One sheet (S-02) was A0 while others were A2. FIX: one paper size per set, enforced.
- Dimension text on hatch / over member lines: put dimensions outside the figure; tenon sizes go in notes.
- A leader anchor inside another object's text box can never be placed: move the anchor, do not widen the region.

- 2026-11-17 dashed lines exported as hundreds of separate segments (sheetlib expand_dash) -> Affinity unusable. Rule: one path + dash attribute, in SVG/PDF/PPTX.
- 2026-11-17 sheets showed a Karamba/Rhino screenshot as main figure and A3 only -> Rule: line drawing dominant, raster < 15%, A2 default, portrait/landscape by content, scale always present.
- 2026-11-17 kop: portrait must drop LEGALISASI + NOMOR LEMBAR; DWG import via Rhino MCP hangs, use the reference PDF.
- 2026-11-17 boxed cards / grid tables / numeric calc on an architecture sheet read as 'AI' and as civil-engineering content. Rule: no card boxes, no gridded tables, no kN/kPa/formulas; show what exists, its form, the direction of load path, and open questions for the civil engineer.
- 2026-12-01 potongan dinilai sesak (bingkai tebal + sidebar + kop, titik merah, leader diagonal menyilang, tulangan 1:50 jadi gumpalan, teks "BENTANG ANTAR SUMBU") -> section-playbook.md bagian 7; lihat PNG terhadap daftar itu sebelum selesai.
- 2026-12-01 qa_text lolos padahal dua blok jadwal menempel tanpa jarak (hanya tumpang tindih kotak yang diuji) -> penjadwal anotasi harus assert jarak antar blok (judul + n baris), lalu tetap lihat PNG.
