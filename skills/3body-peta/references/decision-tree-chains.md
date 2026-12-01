# Decision tree and canonical chains (moved verbatim from SKILL.md lines 66-199)
## Library + Tool Selection — Structured Decision Tree

**Step 1**: Use TOOL_INDEX.md Quick Router table to identify the primary tool.
**Step 2**: Follow the decision tree below to confirm library choice and chain.
**Step 3**: Read the referenced file before generating code.

### Decision Tree

```
What is the user trying to DO?

VISUALIZE ──────────────────────────────────────────────────────────────────
  Local GeoTIFF/shapefile on disk?
    → library: leafmap
    → tools: make_leafmap() + add_raster_with_colorbar()

  Need live cloud satellite imagery (no download)?
    GEE account available?  YES → library: geemap + GEE → gee_to_leafmap()
                            NO  → library: leafmap → load_stac_layer() (Planetary Computer)

  Before/after comparison?
    → library: leafmap → compare_rasters(path_left, path_right)

CLASSIFY / MEASURE ─────────────────────────────────────────────────────────
  Vegetation, water, temperature, fire, air quality?
    → library: geemap + GEE
    → tools: step_export_gee_composite() → compute_indices_s2() [gee_toolkit.py]
    → see: workflows.md for the specific workflow (W1=NDVI, W3=flood, W5=LST...)

  Land cover classification?
    Server-side only (no download)?    → GEE Dynamic World / ESA WorldCover in GEE
    Local pre-trained model?           → geoai_classify_landcover(model="dynamic_world")
    Custom training data available?    → geoai Trainer (geoai.md Workflow 5)

  Forest loss / deforestation?
    → library: geemap + GEE → Hansen GFC → quick-start-templates.md T4

EXTRACT OBJECTS ─────────────────────────────────────────────────────────────
  Buildings / structures?
    Quality > Speed?    → step_extract_with_geoai("buildings")   [geoai pre-trained model]
    Speed > Quality?    → samgeo_auto_segment()                  [SAM2 zero-shot]
    Have text prompt?   → samgeo_segment_prompted(type="text", text_prompt="building")

  Roads, rivers, fields, or ANY object class?
    → samgeo_segment_prompted(type="text", text_prompt="road")
    OR samgeo_auto_segment() [everything]

  Clicked point / drawn box in Jupyter?
    → samgeo_segment_prompted(type="point") or (type="box")

DETECT CHANGE ───────────────────────────────────────────────────────────────
  Forest loss (annual, since 2001)?
    → geemap + GEE → Hansen GFC → quick-start-templates.md T4

  Simple spectral difference between two dates?
    → GEE: two composites → subtract → threshold → workflows.md W12

  AI-based multi-temporal change (urban expansion, flood damage, construction)?
    → geoai_detect_change(image_before, image_after)

EXPORT / DELIVER ────────────────────────────────────────────────────────────
  To ArcGIS Pro (raster)?   → export_image_local() [gee_toolkit.py]
  To ArcGIS Pro (vector)?   → step_add_to_arcgis()
  Shareable HTML (client)?  → export_map_html()
  Large area to Drive?      → export_image_drive() [gee_toolkit.py]

BUILD AI TRAINING DATASET ────────────────────────────────────────────────────
  ⚠ Run in geeflow_env (separate from geemap_env — requires TF, JAX, Beam)
  Need multi-source labeled dataset from GEE imagery?
    → library: GEEFlow → references/geeflow.md
    → scripts/geeflow_toolkit.py: build_*_config() + run_dataset_generation()

  Choosing between GEEFlow and geoai make_chips():
    Source is GEE cloud (no local files)?  → GEEFlow
    Need S1 + S2 + DEM + land cover fused? → GEEFlow
    Need temporal sampling (multi-year)?   → GEEFlow
    Have local GeoTIFFs already?           → geoai.make_chips()
    Just training on one imagery type?     → geoai.make_chips()

  Standard pipeline for AI training data:
    Step 1: Prepare labels CSV (lat, lon, split) → labels_csv_to_df()
    Step 2: Configure sources → build_forest_loss_config() or build_urban_change_config()
    Step 3: Run pipeline → run_dataset_generation()
    Step 4: Compute stats → run_stats_computation()
    Step 5: Convert to chips → tfds_to_geotiff_chips() → geoai.Trainer()
```

### Canonical Chains (copy the full chain, not individual tools)

```python
# Chain A — GEE + geoai + ArcGIS Pro (building extraction)
export  = step_export_gee_composite("project", "Surabaya, ID", "2024-01-01", "2024-12-31", out_dir, bands="all")
result  = step_extract_with_geoai(export, out_dir, feature="buildings")
m, html = step_review_on_leafmap(export, result)
step_add_to_arcgis(result)

# Chain B — GEE + samgeo (zero-shot segmentation)
export  = step_export_gee_composite(...)
seg     = samgeo_auto_segment(export.imagery_path, out_dir, model_version=2)
m       = samgeo_visualize(export.imagery_path, seg)
step_add_to_arcgis(seg)

# Chain C — GEE + LangSAM (text-prompted)
export  = step_export_gee_composite(...)
seg     = samgeo_segment_prompted(export.imagery_path, out_dir, prompt_type="text", text_prompt="building")
step_add_to_arcgis(seg)

# Chain D — STAC + geoai (no GEE account)
m = make_leafmap(center=[-6.2, 106.8], zoom=10)
load_stac_layer(m, "sentinel-2-l2a", [106.5,-6.5,107.0,-6.0], "2024-06-01/2024-09-30", ["B04","B03","B02"])
# Download imagery manually, then:
result = step_extract_with_geoai("downloaded_image.tif", out_dir)

# Chain E — Change detection (before/after)
before  = step_export_gee_composite(..., start_date="2019-01-01", end_date="2019-12-31", ...)
after   = step_export_gee_composite(..., start_date="2024-01-01", end_date="2024-12-31", ...)
change  = geoai_detect_change(before.imagery_path, after.imagery_path, out_dir)
m       = compare_rasters(before.imagery_path, after.imagery_path)
step_add_to_arcgis(change["vector_path"])

# Chain F — GEEFlow → geoai custom model training (AI dataset pipeline)
# ⚠ Activate geeflow_env first
from geeflow_toolkit import labels_csv_to_df, build_forest_loss_config, run_dataset_generation
from geeflow_toolkit import run_stats_computation, tfds_to_geotiff_chips

df      = labels_csv_to_df(lat_lon_list, output_path="labels.csv")
config  = build_forest_loss_config("labels.csv", "/tmp/tfds", years=[2021,2022,2023])
result  = run_dataset_generation("my_config.py", "forest_loss:1.0.0", "/tmp/tfds", "my-gcp-proj")
stats   = run_stats_computation("forest_loss", "/tmp/tfds")
n       = tfds_to_geotiff_chips("forest_loss:1.0.0", "/tmp/tfds", "/tmp/chips")
# Now switch to geemap_env and train with geoai
# trainer = geoai.Trainer(task="segmentation", ...)
# trainer.train(chip_dir="/tmp/chips", ...)
```
