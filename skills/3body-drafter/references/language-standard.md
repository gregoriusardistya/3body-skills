# Language, notation and documentation standard (applied by 3body-drafter)
Source: user-supplied framework (ISO/NCS/CAD conventions) + checks. Status tags: [VERIFIED] I confirmed it; [USER-SOURCE] taken from the user's document, not independently verified; [OFFICE] recommended office setting, not mandated.

## 1. Three levels (why sheets differ and what we fix)
L1 International/national: ISO, SNI, NCS. L2 Industry/project: sheet sequence, discipline coordination, detail references, naming. L3 Office CAD/BIM manual: fonts, text heights, lineweights, hatch scale, layers, blocks, plot styles. 3body-drafter owns L3 (`standard.json`); L1 is cited, never paraphrased as mandatory when it is not.
## 2. Standards map
| Standard | Governs | Status |
|---|---|---|
| ISO 7519 (2025 ed.; 2024 ed. also listed as current by national bodies) | presentation of construction drawings, general arrangement and assembly, mainly building/architecture | [VERIFIED listing, scope text; edition to confirm at iso.org] |
| ISO 128 series | lines, views, sections (128-3 hatching) | [VERIFIED 128-3 replaced 128-50/-40/-44] |
| ISO 129 | dimensioning | [USER-SOURCE] |
| ISO 5457 / 9431 | sheet sizes / drawing, text and title-block spaces | [USER-SOURCE] |
| ISO 7200 | title-block data fields | [USER-SOURCE] |
| ISO 3098 | lettering | [USER-SOURCE] |
| ISO 13567 | CAD layer organisation | [USER-SOURCE] |
| ISO 22014:2024 | reusable object/symbol libraries | [USER-SOURCE] |
| NCS v7 (AIA layers + CSI UDS) | drawing-set organisation, layers, symbols | [USER-SOURCE, "Sept 2025"] |
| SNI (BSN) | Indonesian practice; ISO is NOT automatically mandatory in Indonesia | [USER-SOURCE] |
Caveat: our working layers `A-STRC-*` are not NCS names (NCS: structure under `S-`). State "working layer names, map before issue".
## 3. Information hierarchy on every drawing
Document identity (project, discipline, no., revision, status) > drawing identity (type, scale) > geometry > construction information (material, dimension, connection, tolerance, sequence) > references (sheet/detail/spec). A pretty section with no fixing spec is incomplete.
## 4. Text rules [OFFICE]
Title 5 mm; view title 3.5-5; notes 2.5; dense notes >= 2.0; dimension 2.5; line spacing 1.3-1.5x; gap between note groups 5-8 mm; layout module 5/10 mm; gap between drawing groups 10-20 mm. Sizes are PAPER mm, independent of scale (1:5 model: 2.5 mm = 12.5 model mm). One typeface family, max 4 text styles, CAPS for labels/titles, sentence case ok for long specs, abbreviations defined once, none unexplained in structural/safety notes.
## 5. Note grammar (controlled language)
COMPONENT > MATERIAL/SPECIFICATION > DIMENSION > CONNECTION/ACTION > REFERENCE.
EN: CAST-IN-PLACE REINFORCED CONCRETE COMPRESSION RING. DIMENSIONS AND REINFORCEMENT TO STRUCTURAL DESIGN. PROVIDE CONTINUOUS DEVELOPMENT OF REINFORCEMENT FROM RADIAL RIBS INTO RING AS DETAILED BY STRUCTURAL ENGINEER.
ID: CINCIN TEKAN BETON BERTULANG COR DI TEMPAT. DIMENSI DAN PENULANGAN SESUAI HASIL PERENCANAAN STRUKTUR. SEDIAKAN PENYALURAN TULANGAN KONTINU DARI RUSUK RADIAL KE CINCIN TEKAN SESUAI DETAIL INSINYUR STRUKTUR.
Never write bare "CONCRETE CONNECTION DETAIL". Never invent bar sizes/lengths: write "TO STRUCTURAL DESIGN" and mark GUESS if shown at all. One language per sheet (default ID), abbreviation list on the G sheet or legend.
## 6. Glossary EN-ID (professional translations, NOT SNI-prescribed)
general arrangement drawing = gambar susunan umum; construction detail = detail konstruksi; section = potongan; elevation = tampak; plan = denah; reinforced concrete = beton bertulang; cast-in-place = beton cor di tempat; compression ring = cincin tekan; reinforcement = tulangan; anchor bolt = baut angkur; base plate = pelat dasar; embedded plate = pelat tanam; welded/bolted connection = sambungan las/baut; waterproofing membrane = membran kedap air; sealant = bahan penyegel/sealant; typical detail = detail tipikal; NTS = TBS (tidak berskala); verify on site = verifikasi di lapangan; refer to structural drawings = lihat gambar struktur; mortise = lubang purus (mortis); tenon = purus; dowel = pasak; birdsmouth = takikan dudukan usuk; rafter = usuk/kasau; ridge beam = balok bubungan; ring beam = balok keliling; hip rafter = jurai.
## 7. Sheet set and cross-reference [OFFICE]
Series: G general, A architecture, S structure, M/E/P services. Numbering by type: 1xx plans, 2xx elevations, 3xx sections, 4xx enlarged plans, 5xx details, 6xx schedules. Roof frame example: S-101 framing plan 1:100, S-301 sections 1:50, S-401 enlarged 1:20, S-501 typical junction 1:10, S-502 connection details 1:5/1:10, S-503 sequence NTS. Detail bubble "03 / S-501" = detail 03 on sheet S-501; keep identical everywhere.
## 8. Design vs shop vs placing drawings
Our sheets are DESIGN-INTENT drawings. Not shop/fabrication/placing drawings (those need bar marks, bends, laps, cover, schedules by engineer/fabricator). Put "DESAIN - BUKAN GAMBAR PRODUKSI" in the title block status when relevant.
## 9. Drafting manual chapters (when the user wants the office manual)
1 Administration 2 Sheet layout 3 Graphic hierarchy 4 Typography & language 5 Material representation 6 Dimensioning & symbols 7 CAD & BIM library (layers, blocks, file naming, plot styles) 8 Detail documentation 9 Quality control (constructability, cross-refs, revision audit). Principle: standardise the language of the drawings, not only their look.
