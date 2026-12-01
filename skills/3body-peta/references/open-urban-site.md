# Open-data neighbourhood study (no accounts, no installs)
Verified on Bandung, 2026-11-29: 800 m around a 2 ha site, about 6 minutes from nothing to metrics.

## Run (QGIS Python; inside an open project use qgis-mcp `execute_code`)
```python
sys.path.insert(0, r'<skill>\scripts')
from open_urban import fetch          # 1. download once, cached by bbox
from urban_rings import run           # 2. indicators
fetch(tuple(site.buffer(radius + 300).to_crs(4326).total_bounds), data_dir)
run(site.geometry.iloc[0], data_dir, out_gpkg, rings=range(100, radius + 1, 100))
```
`site` is a GeoSeries/GeoDataFrame in metric CRS; the polygon passed to `run` must be a Polygon in the manifest's UTM zone. Buffer the download by at least 300 m beyond the largest ring so network and access results are not cut at the edge. Re-run one source with `only=("lst",), force=True`.

## What comes out
| Layer | Use |
|---|---|
| cincin / `_profil.csv` | every indicator per distance ring (distance-decay story) |
| sektor | same indicators per 45° wedge (which direction differs) |
| grid | 100 m cells for heat maps |
| massa | footprints with walking distance to site and to six basic needs |
| jaringan, simpang | street graph, sampled betweenness, distance from site, junctions |
| isokron | walkshed per band and its ratio to the circle |
| poi | Overture + OSM, categorised and de-duplicated |
Rasters stay in `data_dir`: ndvi, lst, dem, worldcover, population.

## Question → indicator
Form: tutupan_bangunan_pct, massa_per_ha, massa_median_m2. Connectivity: simpang_per_ha, jalan_m_per_ha, orientasi_teratur, rasio_memutar, rasio_jangkauan. Services: poi_per_ha, poi_ragam, akses_*_pct. Environment: ndvi, vegetasi_pct, suhu_permukaan_c, elevasi_m.

## Check these before writing a finding
- HRSL population can be flat over a whole district (about 280/ha in every ring here): report the total as modelled, never a density map unless the values vary.
- Transport stops are barely mapped (angkot has none): treat transit access as weak evidence, and say so when one sector reads far lower.
- Building heights are almost absent in open data: no floor-area ratio at this scale without a height source.
- Compare Overture coverage with a better local source in one block and state the completeness (88% here).
- Landsat temperature is native 100 m surface temperature; DEM is a surface model with roofs. Neither is a field measurement.
- The site ring is tiny: per-hectare values there swing widely.
- POI categories come from `urban_rings.kat` (rule order matters). After changing a rule run `tests/test_urban.py`, and print the most common types left in "Lainnya".

## QGIS layout pitfalls (each one cost a rerun)
- A LinearRing written to GeoPackage loads with no renderer: convert to LineString. Force MultiPolygon for buffers and differences (GeometryCollection breaks the same way).
- Line symbols draw nothing on polygon layers: use an outline fill.
- Qt reads 8-digit hex as #AARRGGBB.
- Clip the view to a study radius with `QgsInvertedPolygonRenderer` filled with translucent paper colour.
- One map theme per layout and followVisibilityPreset on the map item; give each layout family its own layer group and name prefix so a rebuild replaces only itself. A rebuild discards manual layout edits: say so.
- After building, leave only one overview theme visible on the canvas, then `waitWhileRendering()` before any screenshot.
- Discrete raster legends show a "Band 1" node: hide it with `QgsMapLayerLegendUtils.setLegendNodeOrder`.
- Export low-DPI previews only to look at them; the deliverable is the layout inside the project.
