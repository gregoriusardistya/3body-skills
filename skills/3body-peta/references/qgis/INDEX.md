# QGIS / PyQGIS router (read this, then ONE guide)

Source: Impertio-Studio/QGIS-Claude-Skill-Package @ cd87407 (2026-03-30), MIT, © 2026 OpenAEC Foundation; see LICENSE here. The 19 skills were converted to on-demand guides: `<group-topic>/guide.md` + `references/{methods,examples,anti-patterns}.md`. Frontmatter was removed; the text is otherwise unchanged. Targets QGIS 3.44+ / PyQGIS 3.x, with QGIS 4 notes.
A name like `qgis-impl-raster-analysis` inside a guide means `impl-raster-analysis/guide.md`.

## Route by task
| Task | Guide |
|---|---|
| Plan an analysis, choose vector vs raster, chain operations | agents-analysis-orchestrator |
| Full map: load → style → label → layout → export | agents-map-generator |
| Script context (console / standalone / plugin / processing), project lifecycle, threading | core-architecture |
| CRS, transforms, distances/areas | core-coordinate-systems |
| Load data, layer URIs, formats, GeoPackage | core-data-providers |
| Layer invalid / fails to load / encoding / GPKG lock | errors-data-loading |
| Wrong position, datum warning, lat/lon swap | errors-projections |
| 3D view, terrain, point clouds | impl-3d-visualization |
| Georeference a scan, old site plan or drawing (GCPs) | impl-georeferencing |
| Routing, shortest path, service area (walking distance) | impl-network-analysis |
| PostGIS | impl-postgis |
| Print layout, atlas, PDF/SVG export | impl-print-layouts |
| DEM, slope, aspect, hillshade, contours, map algebra | impl-raster-analysis |
| Buffer, clip, intersect, dissolve, joins | impl-vector-analysis |
| WMS/WFS/WMTS/XYZ, QGIS Server | impl-web-services |
| Expressions (filter, label, field calc) | syntax-expressions |
| Write a QGIS plugin | syntax-plugins |
| processing.run(), custom algorithms, batch | syntax-processing-scripts |
| Features, editing, geometry, spatial index | syntax-pyqgis-api |
Read `references/methods.md` (API), `examples.md` or `anti-patterns.md` of that guide only when the guide's own text points you there.

## 3BODY site recipe: terrain → Rhino (most common use)
1. DEM: local file, or Copernicus DEM 30 m via GEE (see ../gee-cheatsheet.md). State source, resolution, date.
2. Reproject to a metric UTM CRS before any slope/area/contour (e.g. West Java ≈ UTM 48S, EPSG:32748; compute the zone from longitude, never assume). Guide: core-coordinate-systems.
3. Clip to the site plus a margin; slope (degrees and %), aspect, hillshade; contours with `gdal:contour` at the interval the design needs (e.g. 0.5–1 m). Guide: impl-raster-analysis.
4. Export contours/site boundary/GSB to DXF or GeoPackage in the same metric CRS; record the origin offset so Rhino sits on the site datum. Hand to 3body-rhino-gh.
5. Report: slope classes vs the ≤1:12 ramp rule, the low and high grade under each footprint, data limits (a 30 m DEM is not a survey).

## Running PyQGIS on this machine
QGIS is installed at `E:\QGis` (checked 2026-11-29). When the `qgis-mcp` tools answer, run code inside the open project with `execute_code`; scripts then see the live layers, themes and layouts. Without MCP, use QGIS's own Python (`E:\QGis\bin\python-qgis*.bat`), not the system `py`. Present there: GDAL with Parquet, geopandas, shapely, scipy, networkx, rasterio. Absent: osmnx, scikit-learn, scikit-image, overturemaps. Never install packages without a yes.
