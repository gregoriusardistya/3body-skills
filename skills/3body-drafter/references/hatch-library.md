# Hatch library
ASK THE USER FIRST (intake): (a) their own library (.pat / .dxf / .svg or a folder), (b) skill core, (c) none. Resolve with scripts/asset_lib.py; user path > env 3BODY_ASSETS > bundled core.
Core vector fills (hatches.FILLS): concrete_line, precast_line, concrete (dots+triangles), concrete_rc, spesi, trasram, batu_kali, bata, steel, earth, gravel; timber_long / timber_end; insulation_wool. dxfkit.HATCH holds the simple pattern fallbacks.
.pat file: assets/hatch/3body-sni.pat (6 patterns, CRLF, ASCII). Validate: python3 scripts/pat_check.py file.pat. Import a user .pat: pat_check.parse(path) -> names + lines; add an entry to the library manifest.
Rules: narrow layer, 45 degree family, alternate directions between neighbours, legend mandatory, never hatch through text.
