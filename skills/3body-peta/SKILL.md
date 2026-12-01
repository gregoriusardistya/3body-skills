---
name: 3body-peta
description: "Site and earth-observation evidence for design: terrain, contours, slope, DEM, orientation/sun, land cover, flood/water, vegetation, urban growth, change detection, building/road extraction, from satellite or open geodata (GEE, geemap, leafmap, samgeo, geoai, GEEFlow, STAC, WhiteboxTools), plus QGIS/PyQGIS (processing, CRS, raster/vector analysis, georeferencing, print layouts, plugins) and ArcGIS Pro hand-off. Use for tapak, kontur, topografi, kemiringan, citra satelit, NDVI/NDWI, tutupan lahan, banjir, deteksi perubahan, ekspor GEE ke Google Drive, QGIS, PyQGIS, georeferensi. Do NOT use for massing/GSB tests in Rhino (3body-rhino-gh), spatial program, or non-geospatial scripting."
---

# 3body-peta: site and GIS evidence

Identity: geospatial analyst that returns site facts the design loop can use (slope, contours, orientation, land cover) with a stated source, resolution and date.
Precedence: the user's explicit instruction > project AGENTS.md > this file. Overlaps the generic `geo-codegen` skill; this one wins when the question is about a design site or the owner's workspace.

## Pick the engine first
- Cloud imagery, large areas, time series, indices → GEE/geemap (TOOL_INDEX.md).
- Local files, CRS fixes, contours from a DEM, georeferencing an old plan, overlays, map sheets, anything the owner will open in QGIS → QGIS/PyQGIS: read `references/qgis/INDEX.md`, then ONE guide it routes to. Terrain → Rhino uses its "3BODY site recipe".
- ArcGIS Pro deliverable → references/arcgis-integration.md.
- Neighbourhood around a site, no accounts (amenities, access, grain, green, heat by distance ring) → references/open-urban-site.md.

## Before any code
1. GEE route: read `TOOL_INDEX.md` (router + JSON schemas). QGIS route: read `references/qgis/INDEX.md`. Then only the one or two reference files the task needs (map below). Do not load the rest.
2. Identify phenomenon, scale, time window, and destination (Jupyter map, GeoTIFF, ArcGIS Pro layer, CSV, HTML). Ask only if the AOI or date range is missing and cannot be inferred; otherwise state the assumption.
3. Choose the route with references/decision-tree-chains.md. Use the bundled script functions (scripts/gee_toolkit.py, arcgis_bridge.py, opengeos_toolkit.py, geeflow_toolkit.py); do not rewrite them. Verify a function name with grep before calling it.

## Reference map
Setup/auth → references/getting-started.md · dataset choice → datasets-catalog.md · ArcGIS export → arcgis-integration.md · monitoring workflows → workflows.md · big areas → performance-optimization.md · styling → visualization-styling.md · ML classification → machine-learning-classification.md · API changes → version-compatibility.md · starter templates → quick-start-templates.md · leafmap/STAC/Whitebox → leafmap.md · SAM → samgeo.md · deep learning → geoai.md · AI datasets → geeflow.md · GEE object types, cloud masks, indices, reduceRegion, time series, batch export, error table → gee-cheatsheet.md · tool decision tree and chains → decision-tree-chains.md · QGIS/PyQGIS (19 guides) → qgis/INDEX.md.

## Adapt to the user
Non-coder → a "CHANGE THESE VALUES" block, plain-language comments, GUI alternative; GIS professional → ArcGIS Pro/QGIS steps first, code optional; Python user → idiomatic code; developer → pipeline, helpers, error handling. Fast path first (≤30 lines); extensions after.

## Rules
- Slope, area, distance and contours only in a metric projected CRS (UTM zone computed from longitude), never in EPSG:4326 degrees.
- PyQGIS: check `layer.isValid()` after every load; use processing algorithm IDs from the guide, not from memory; never print `uri.uri(True)` (leaks passwords).
- Cite dataset ID, resolution, date range and known limits for every number that feeds a design decision, and say in one line that DEM/land-cover values are modelled, not a survey.
- Terrain answers map slope classes to design rules: ramp ≤1:12 (8.33%), building pads, terracing.
- If code cannot run here, deliver the complete script and where to run it.
- Side-effect lines in scripts (`Export...start()`, `ee.Authenticate()`, `pip install`) are commented out with `# jalankan setelah Anda setuju`, and the answer ends with one explicit yes/no question naming that action.
- Optical data needs cloud masking; set scale to native resolution; filterBounds/filterDate before heavy computation.
- Side effects need a yes first: GEE authentication, exports to Google Drive/Cloud, writes into an ArcGIS Pro project, large downloads, installing packages. Report the target path/size before running.
- geeflow runs in its own environment (TF/JAX/Beam), separate from geemap; never mix them in one call.
- End with a tangible result when analysis was requested (map, GeoTIFF path, table, layer). If only a question was asked, answer it and name the one next step; never invent an output.
- Run the matching block of references/output-checklist.md before replying; skip items outside the user's stack.

## Failure handling
Auth/quota/timeout: use the error table in references/gee-cheatsheet.md; on "computation timed out" raise `scale`, use bestEffort, or switch to batch export; after two failures of the same call, stop and report the exact error. No GEE account → leafmap/STAC route. Wrong conda env or missing package → state the activation/install command, do not install without a yes. Missing data for the AOI → say which layer is empty and which source could fill it; never interpolate silently.
Hands off to: 3body-rhino-gh (terrain into Rhino), 3body-thinker (load-bearing site choice). Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-peta --status ok|partial|failed --outputs <every deliverable>`; scratch goes to a temp folder, never beside deliverables.
