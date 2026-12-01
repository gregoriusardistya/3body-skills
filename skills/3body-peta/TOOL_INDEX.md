# Tool Index — geemap-arcgis Skill
# Single source of truth for tool discovery, schema, and composition

## Quick Router

Given a user request, route to the tool using this table:

| User Intent | Primary Tool | Library | Reference |
|-------------|-------------|---------|-----------|
| Cloud-free satellite composite | `step_export_gee_composite` | geemap + GEE | quick-start-templates.md T1 |
| Vegetation / NDVI / crop health | `step_export_gee_composite` → NDVI index | geemap + GEE | workflows.md W1 |
| Flood extent (works through clouds) | `gee_flood_sar` | geemap + GEE | workflows.md W3 |
| Land cover classification (pre-trained) | `geoai_classify_landcover` | geoai | geoai.md W2 |
| Building footprints (pre-trained AI) | `step_extract_with_geoai` | geoai | geoai.md W1 |
| Segment anything zero-shot | `samgeo_auto_segment` | samgeo | samgeo.md |
| Segment by text prompt | `samgeo_segment_prompted` (text) | samgeo | samgeo.md LangSAM |
| Forest loss detection | `gee_forest_loss` | geemap + GEE | workflows.md W6 |
| Urban heat island / temperature | `gee_lst_landsat` | geemap + GEE | quick-start-templates.md T5 |
| Change detection (AI) | `geoai_detect_change` | geoai | geoai.md W3 |
| Interactive map (no GEE) | `make_leafmap` + `add_raster_with_colorbar` | leafmap | leafmap.md |
| Planetary Computer / STAC access | `load_stac_layer` | leafmap | leafmap.md STAC |
| Before/after comparison | `compare_rasters` | leafmap | leafmap.md Split |
| WhiteboxTools (terrain, hydro) | via leafmap | leafmap | leafmap.md WBT |
| Export to ArcGIS Pro (vector) | `step_add_to_arcgis` | arcpy | arcgis-integration.md |
| Export to ArcGIS Pro (raster) | `export_image_local` | geemap | arcgis-integration.md |
| Shareable HTML map | `export_map_html` | leafmap | leafmap.md |
| AI training dataset from GEE | `run_dataset_generation` | GEEFlow | geeflow.md |
| Multi-source GEE dataset config | `build_forest_loss_config` / `build_urban_change_config` | GEEFlow | geeflow.md |
| Convert GEE dataset to chips | `tfds_to_geotiff_chips` | GEEFlow | geeflow.md |

---

## Decision Tree

```
START: What is the primary goal?

├── VISUALIZE / EXPLORE
│   ├── Have local GeoTIFF/shapefile?
│   │   └── YES → make_leafmap() + add_raster_with_colorbar()
│   ├── Need cloud satellite imagery?
│   │   ├── Have GEE account? → step_export_gee_composite()
│   │   └── No GEE account? → load_stac_layer() (Planetary Computer)
│   └── Need before/after comparison?
│       └── compare_rasters()
│
├── MEASURE / CLASSIFY
│   ├── Vegetation index (NDVI, NDWI, EVI)?
│   │   └── step_export_gee_composite() → compute_indices_s2() [gee_toolkit.py]
│   ├── Land cover map?
│   │   ├── Server-side (GEE) → Dynamic World or ESA WorldCover in GEE
│   │   └── Local DL model → geoai_classify_landcover()
│   ├── Forest loss?
│   │   └── Hansen GFC in GEE → workflows.md W6
│   └── Temperature / heat island?
│       └── Landsat LST in GEE → quick-start-templates.md T5
│
├── EXTRACT OBJECTS
│   ├── Buildings / structures?
│   │   ├── High-quality (pre-trained model) → step_extract_with_geoai("buildings")
│   │   └── Zero-shot, quick → samgeo_auto_segment()
│   ├── Segment everything in image?
│   │   └── samgeo_auto_segment()
│   ├── Segment specific object by name?
│   │   └── samgeo_segment_prompted(prompt_type="text", text_prompt="building")
│   ├── Segment at clicked point?
│   │   └── samgeo_segment_prompted(prompt_type="point")
│   └── Segment inside drawn box?
│       └── samgeo_segment_prompted(prompt_type="box")
│
├── DETECT CHANGE
│   ├── Simple spectral change?
│   │   └── GEE: two composites → subtract → threshold → workflows.md W12
│   ├── Forest loss (annual since 2001)?
│   │   └── Hansen GFC → quick-start-templates.md T4
│   └── AI-based change detection?
│       └── geoai_detect_change()
│
└── EXPORT / SHARE
    ├── To ArcGIS Pro (raster)? → export_image_local() [gee_toolkit.py]
    ├── To ArcGIS Pro (vector)? → step_add_to_arcgis()
    ├── To shareable HTML? → export_map_html()
    └── To Google Drive (large area)? → export_image_drive() [gee_toolkit.py]
│
└── BUILD AI TRAINING DATASET (⚠ use geeflow_env, NOT geemap_env)
    ├── Have sample locations CSV?
    │   └── NO → labels_csv_to_df()
    ├── Forest / land cover dataset?
    │   └── build_forest_loss_config() → run_dataset_generation()
    ├── Urban change dataset?
    │   └── build_urban_change_config() → run_dataset_generation()
    ├── Custom multi-source config?
    │   └── build_s2_source_config() + build_s1_source_config() + build_dem_source_config()
    ├── Need normalization stats?
    │   └── run_stats_computation() → load_band_stats()
    └── Need chips for geoai.Trainer?
        └── tfds_to_geotiff_chips()
```

---

## Tool Schemas (12 Core Tools)

### 1. `step_export_gee_composite`
**Library**: geemap + GEE
**Atomic action**: Export a cloud-free Sentinel-2 composite from GEE to a local GeoTIFF.
**Use when**: need satellite imagery for downstream processing (samgeo, geoai, ArcGIS Pro).

```yaml
preconditions:
  - ee.Initialize(project=gee_project) will be called inside function
  - geemap and earthengine-api installed
  - internet access required
  - valid GEE cloud project ID

arguments:
  gee_project:
    type: string
    required: true
    example: "my-gee-project-id"

  location:
    type: string | [float, float, float, float]
    required: true
    description: Place name (geocoded) or [xmin, ymin, xmax, ymax] bbox in WGS84
    example: "Surabaya, Indonesia"  OR  [110.0, -7.5, 111.0, -6.5]

  start_date:
    type: string (YYYY-MM-DD)
    required: true
    example: "2024-01-01"

  end_date:
    type: string (YYYY-MM-DD)
    required: true
    example: "2024-12-31"

  output_dir:
    type: string (path)
    required: true
    example: "C:\\GIS\\outputs\\surabaya"

  bands:
    type: enum
    values: ["rgb", "nir_rgb", "all"]
    default: "rgb"
    note: Use "all" if result will feed into geoai (needs NIR, SWIR)

  scale_m:
    type: int
    range: [10, 500]
    default: 10
    note: 10=S2 native; 30=Landsat-like; increase for large areas (performance)

  cloud_cover_max:
    type: int
    range: [0, 100]
    default: 20

returns:
  type: ExportResult
  fields:
    imagery_path: string (path to GeoTIFF)
    crs: string (e.g. "EPSG:4326")
    resolution_m: int
    bands: list[string]
    status: "success" | "failed"
    error: string | null

chains_with: [step_extract_with_geoai, samgeo_auto_segment, samgeo_segment_prompted, add_raster_with_colorbar]
performance:
  duration_sec: 45-90
  gpu_required: false
  internet_required: true
```

---

### 2. `step_extract_with_geoai`
**Library**: geoai
**Atomic action**: Apply a pre-trained deep learning model to extract features from a local GeoTIFF.
**Use when**: need production-quality feature extraction (buildings, land cover) without training.

```yaml
preconditions:
  - geoai-py installed (pip install geoai-py)
  - imagery_path must exist and be a valid GeoTIFF with CRS
  - GPU strongly recommended for images >2048px

arguments:
  imagery_path:
    type: string | ExportResult
    required: true
    note: Accepts ExportResult.imagery_path directly from step_export_gee_composite

  output_dir:
    type: string (path)
    required: true

  feature:
    type: enum
    values: ["buildings", "land_cover", "change"]
    default: "buildings"

  tile_size:
    type: enum
    values: [128, 256, 512, 1024, 2048]
    default: 512
    note: Reduce to 256 if CUDA out of memory

  min_area_m2:
    type: float
    range: [1.0, 100000.0]
    default: 20.0

returns:
  type: ExtractionResult
  fields:
    vector_path: string
    feature_count: int | null
    model_used: string
    status: "success" | "failed"
    error: string | null

chains_with: [step_review_on_leafmap, step_add_to_arcgis, compare_rasters]
performance:
  duration_sec: 120-1200
  gpu_required: recommended
  gpu_vram_gb: 8
```

---

### 3. `samgeo_auto_segment`
**Library**: samgeo (segment-geospatial)
**Atomic action**: Segment all objects in a GeoTIFF automatically using SAM2 (zero-shot).
**Use when**: need to delineate all objects with no pre-defined classes and no training data.

```yaml
preconditions:
  - segment-geospatial installed (pip install "segment-geospatial[samgeo2]")
  - GPU recommended (CPU works, ~10x slower)
  - First run downloads model (~1-2 GB from HuggingFace; needs internet)

arguments:
  image_path:
    type: string (path)
    required: true

  output_dir:
    type: string (path)
    required: true

  model_version:
    type: enum
    values: [1, 2]
    default: 2
    note: Always use 2 (SamGeo2) for new work; v1 is legacy

  model_size:
    type: enum
    values: ["tiny", "small", "base-plus", "large"]
    default: "large"
    note: Use "tiny" for speed, "large" for accuracy

  min_size:
    type: int
    range: [1, 10000]
    default: 100
    note: Pixels; increase to remove road lines, decrease to keep small buildings

  export_format:
    type: enum
    values: ["gpkg", "shp", "geojson", "parquet"]
    default: "gpkg"

returns:
  type: SegmentationResult
  fields:
    mask_path: string (GeoTIFF with segment IDs)
    vector_path: string
    segment_count: int | null
    model_used: string
    status: "success" | "failed"
    error: string | null

chains_with: [samgeo_visualize, step_add_to_arcgis, geoai_classify_landcover]
performance:
  duration_sec:
    "512x512, SAM2 tiny, GPU": 5
    "4096x4096, SAM2 large, GPU": 300
    "any size, CPU": "10x GPU time"
  gpu_required: recommended
  gpu_vram_gb: 8
```

---

### 4. `samgeo_segment_prompted`
**Library**: samgeo (segment-geospatial)
**Atomic action**: Segment specific objects using text, point, or box prompts.
**Use when**: targeting specific object types ("buildings", "roads") rather than everything.

```yaml
preconditions:
  - For text: pip install "segment-geospatial[text]"
  - For point/box: pip install "segment-geospatial[samgeo2]"
  - GPU recommended

arguments:
  image_path: string (required)
  output_dir: string (required)

  prompt_type:
    type: enum
    values: ["text", "point", "box"]
    required: true

  text_prompt:
    type: string
    required_when: prompt_type == "text"
    valid_examples: ["building", "road", "tree", "water", "agricultural field",
                     "solar panel", "car", "ship", "swimming pool"]

  point_coords:
    type: list[[float, float]]
    required_when: prompt_type == "point"
    note: [[lon, lat], ...] in CRS specified by point_crs

  point_labels:
    type: list[int]
    values: [0, 1]
    required_when: prompt_type == "point"
    note: 1=foreground (include), 0=background (exclude)

  box:
    type: [float, float, float, float]
    required_when: prompt_type == "box"
    note: [xmin, ymin, xmax, ymax] in pixels or geographic CRS

  box_threshold:
    type: float
    range: [0.1, 0.9]
    default: 0.24
    note: Lower = finds more objects (more false positives); raise if too noisy

  export_format:
    type: enum
    values: ["gpkg", "shp", "geojson", "parquet"]
    default: "gpkg"

returns:
  type: SegmentationResult

chains_with: [samgeo_visualize, step_add_to_arcgis]
```

---

### 5. `geoai_classify_landcover`
**Library**: geoai
**Atomic action**: Classify every pixel in a GeoTIFF using a pre-trained land cover model.
**Use when**: need a pixel-level land cover map using Sentinel-2 or similar optical imagery.

```yaml
preconditions:
  - geoai-py installed
  - Input should be Sentinel-2 for best accuracy with pre-trained models
  - GPU recommended

arguments:
  image_path: string (required)
  output_dir: string (required)

  model:
    type: enum
    values: ["dynamic_world", "esa_worldcover", "custom"]
    default: "dynamic_world"
    note: |
      dynamic_world: 9 classes (Water/Trees/Grass/Flooded/Crops/Shrub/Built/Bare/Snow)
      esa_worldcover: 11 classes (more detailed LULC)
      custom: load your own trained model

  tile_size:
    type: enum
    values: [128, 256, 512, 1024, 2048]
    default: 512

returns:
  type: string (path to classified GeoTIFF)
  note: Integer class labels; use DW_PALETTE from visualization-styling.md for display

chains_with: [add_raster_with_colorbar, step_add_to_arcgis]
```

---

### 6. `geoai_detect_change`
**Library**: geoai
**Atomic action**: Detect spatial changes between two co-registered images using a DL model.
**Use when**: mapping urban expansion, deforestation, flood damage, or construction AI-based.

```yaml
preconditions:
  - geoai-py installed
  - Both images must have same CRS and spatial extent
  - GPU recommended

arguments:
  image_before: string (path, required)
  image_after:  string (path, required)
  output_dir:   string (required)

  model:
    type: enum
    values: ["binary", "semantic"]
    default: "binary"
    note: binary=changed/unchanged; semantic=type of change (urban/deforested/flooded)

  threshold:
    type: float
    range: [0.0, 1.0]
    default: 0.5
    note: Higher = fewer but more confident detections

  min_area_m2:
    type: float
    range: [1.0, 100000.0]
    default: 100.0

  export_format:
    type: enum
    values: ["gpkg", "shp", "geojson", "parquet"]
    default: "gpkg"

returns:
  type: dict
  fields:
    status: "success" | "failed"
    change_map: string (path to GeoTIFF)
    vector_path: string
    error: string | null

chains_with: [compare_rasters, step_add_to_arcgis]
```

---

### 7. `make_leafmap`
**Library**: leafmap
**Atomic action**: Create a configured interactive map object.
**Use when**: starting any leafmap visualization session; always call first.

```yaml
preconditions:
  - leafmap installed (pip install leafmap)
  - Jupyter or web environment (for interactivity)

arguments:
  center:
    type: [float, float] | null
    default: [0, 0]
    note: [lat, lon]
  zoom:
    type: int
    range: [1, 20]
    default: 10
  basemap:
    type: string
    default: "OpenStreetMap"
    common_options: ["CartoDB.DarkMatter", "Esri.WorldImagery", "OpenTopoMap"]
  backend:
    type: enum
    values: ["ipyleaflet", "folium", "kepler", "pydeck"]
    default: "ipyleaflet"
    note: Use "folium" if map doesn't render in your environment

returns:
  type: leafmap.Map
  note: Mutable object; pass to add_raster_with_colorbar(), compare_rasters(), etc.

chains_with: [add_raster_with_colorbar, load_stac_layer, samgeo_visualize, export_map_html]
```

---

### 8. `add_raster_with_colorbar`
**Library**: leafmap
**Atomic action**: Add a single-band raster layer with a matching colorbar to a leafmap Map.
**Use when**: displaying NDVI, DEM, temperature, classified raster, or any continuous/discrete raster.

```yaml
arguments:
  m:            leafmap.Map (required, from make_leafmap)
  raster_path:  string (required)
  colormap:     string, default "RdYlGn" (any matplotlib colormap)
  vmin:         float | null (null = auto)
  vmax:         float | null (null = auto)
  layer_name:   string | null
  colorbar_label: string | null
  opacity:      float [0.0–1.0], default 0.8

returns: null (modifies m in-place)
```

---

### 9. `compare_rasters`
**Library**: leafmap
**Atomic action**: Create a split-panel map comparing two rasters side-by-side.
**Use when**: showing temporal change, comparing two methods, or before/after scenarios.

```yaml
arguments:
  path_left:    string (required)
  path_right:   string (required)
  center:       [float, float] | null
  zoom:         int [1–20], default 11
  label_left:   string, default "Before"
  label_right:  string, default "After"

returns: leafmap.Map (split view; display with `m` in Jupyter)
chains_with: [export_map_html]
```

---

### 10. `load_stac_layer`
**Library**: leafmap + pystac_client
**Atomic action**: Search Microsoft Planetary Computer and add best matching scene to a leafmap Map.
**Use when**: accessing cloud Sentinel/Landsat without a GEE account.

```yaml
preconditions:
  - pip install pystac_client planetary_computer
  - internet access required
  - Planetary Computer API key not required for public collections

arguments:
  m:               leafmap.Map (required)
  collection:      string (required, e.g. "sentinel-2-l2a", "landsat-c2-l2")
  bbox:            [float, float, float, float] (required, [xmin, ymin, xmax, ymax])
  datetime_range:  string (required, "YYYY-MM-DD/YYYY-MM-DD")
  bands:           list[string] | null (e.g. ["B04","B03","B02"])
  layer_name:      string | null
  max_cloud_cover: int [0–100], default 10

returns: bool (True if found and added; False if no results)
```

---

### 11. `step_review_on_leafmap`
**Library**: leafmap
**Atomic action**: Build a review map showing imagery + extracted features from any pipeline step.
**Use when**: quality-checking extraction or segmentation results before delivering to ArcGIS Pro.

```yaml
arguments:
  imagery_path:      string | ExportResult (required)
  extraction_result: ExtractionResult | SegmentationResult (required)
  center:            [float, float] | null
  zoom:              int [10–20], default 13

returns: Tuple[leafmap.Map, string]
  [0]: leafmap.Map (display with `m` in Jupyter)
  [1]: string (path to HTML export for sharing)

chains_with: [step_add_to_arcgis]
```

---

### 12. `step_add_to_arcgis`
**Library**: arcpy
**Atomic action**: Add a vector file to the active ArcGIS Pro map layer panel.
**Use when**: finalizing any pipeline result inside an ArcGIS Pro Notebook.

```yaml
preconditions:
  - Must run INSIDE ArcGIS Pro Notebook (not standalone Python)
  - arcpy must be importable
  - File must exist on disk (from any previous step)

arguments:
  result:
    type: ExtractionResult | SegmentationResult | string
    required: true
    note: Accepts any result object from previous steps OR a direct path string

returns: bool (True = added; False = failed or not in ArcGIS Pro)
```

---

## Tool Chaining Reference

Valid composition chains (output of one feeds input of next):

```
Chain A — GEE + geoai + ArcGIS Pro (building extraction)
  step_export_gee_composite()
    → step_extract_with_geoai("buildings")
      → step_review_on_leafmap()
        → step_add_to_arcgis()

Chain B — GEE + samgeo + leafmap (zero-shot segmentation)
  step_export_gee_composite()
    → samgeo_auto_segment()
      → samgeo_visualize()
        → export_map_html()

Chain C — GEE + samgeo LangSAM + ArcGIS Pro (text-prompted)
  step_export_gee_composite()
    → samgeo_segment_prompted(prompt_type="text", text_prompt="building")
      → step_add_to_arcgis()

Chain D — STAC + geoai + ArcGIS Pro (no GEE account needed)
  make_leafmap()
    → load_stac_layer()      [preview on map]
  step_export_gee_composite() OR download imagery manually
    → step_extract_with_geoai()
      → step_add_to_arcgis()

Chain E — GEE change detection + leafmap comparison
  step_export_gee_composite(start=before, end=before)  [image_before]
  step_export_gee_composite(start=after, end=after)    [image_after]
    → geoai_detect_change(image_before, image_after)
      → compare_rasters(image_before, image_after)     [visual review]
        → step_add_to_arcgis()                         [vector output]

Chain F — GEEFlow AI training dataset pipeline (⚠ geeflow_env)
  labels_csv_to_df(lat_lon_list)                       [DataFame: lat, lon, split]
    → build_forest_loss_config(labels_path, output_dir, years=[2021,2022,2023])
      OR build_urban_change_config(labels_path, output_dir)
      → run_dataset_generation(config_path, "dataset:1.0.0", output_dir, ee_project)
          → run_stats_computation(dataset_name, output_dir)
            → tfds_to_geotiff_chips(dataset_name, output_dir, chips_dir)
              # Switch to geemap_env, then:
              → geoai.Trainer.train(chip_dir=chips_dir, ...)
```

---

---

## GEEFlow Tool Schemas (AI Training Dataset Generation)

> ⚠ **Environment**: Run ALL GEEFlow functions in `geeflow_env`, NOT `geemap_env`.
> `conda activate geeflow_env` before using any function below.

### 13. `run_dataset_generation`
**Library**: GEEFlow (Google DeepMind)
**Atomic action**: Execute the GEEFlow Apache Beam pipeline to generate a TFDS/TFRecord dataset from GEE imagery.
**Use when**: building an AI training dataset with multi-source GEE imagery (S1+S2+DEM+land cover).

```yaml
preconditions:
  - geeflow_env activated (pip install -e . in geeflow repo)
  - GCP project with GEE access and billing enabled
  - Labels CSV exists with lat, lon, split columns
  - Config file exists (Python file returning ml_collections.ConfigDict)

arguments:
  config_path:
    type: string (path)
    required: true
    example: "configs/public/demo.py"
    note: Append :key=value overrides after colon

  dataset_name:
    type: string (TFDS format)
    required: true
    example: "forest_loss:1.0.0"
    note: "name:MAJOR.MINOR.PATCH — use semantic versioning"

  output_dir:
    type: string (path)
    required: true
    example: "C:\\GIS\\outputs\\tfds"

  ee_project:
    type: string
    required: true
    example: "my-gcp-project-id"

  splits:
    type: list[string]
    default: ["train", "val", "test"]
    values: any subset of ["train", "val", "test"]

  num_workers:
    type: int
    range: [1, 64]
    default: 4
    note: Higher = faster but more memory. 4–8 good for local runs.

  file_format:
    type: enum
    values: ["tfrecord", "array_record"]
    default: "tfrecord"

  config_overrides:
    type: dict[str, Any]
    optional: true
    example: {"labels_path": "data/new_labels.csv", "scale": 10}

returns:
  type: DatasetResult
  fields:
    success: bool
    dataset_name: string
    output_dir: string
    split_paths: dict[str, str]
    error: string | None

performance_estimates:
  10_samples: "1–5 min (local, 4 workers)"
  1000_samples: "30–90 min (local, 8 workers)"
  10000_samples: "2–4 hrs (local, 16 workers)"
  100000plus: "Use Dataflow runner on GCP"

error_modes:
  - "EEException: Asset not found → wrong asset ID or access"
  - "Empty dataset → bad lat/lon or AOI outside dataset bounds"
  - "ModuleNotFoundError → wrong env; activate geeflow_env"
  - "Computation timed out → reduce img_width_m or use Dataflow"
```

### 14. `build_forest_loss_config`
**Library**: GEEFlow
**Atomic action**: Create a complete GEEFlow ConfigDict for forest loss / land cover change analysis.
**Includes**: Sentinel-2 (multi-year annual composites), Hansen GFC, optional Sentinel-1 + NasaDEM.

```yaml
arguments:
  labels_path:
    type: string (path to CSV)
    required: true
    note: CSV must have lat, lon, split columns

  output_dir:
    type: string (path)
    required: true

  img_width_m:
    type: int
    default: 480
    range: [64, 2000]
    note: Patch size in meters. 480m = 16 × 30m pixels

  years:
    type: list[int]
    default: [2020, 2022, 2023]
    note: Annual S2 composites will be generated for each year

  include_sar:
    type: bool
    default: true
    note: Adds Sentinel-1 VV/VH seasonal composites (2 per year)

  include_dem:
    type: bool
    default: true
    note: Adds NasaDEM elevation, slope, aspect

returns:
  type: ml_collections.ConfigDict
  note: Pass config object (or save as .py) to run_dataset_generation

chain_compatibility:
  next: run_dataset_generation()
```

### 15. `build_urban_change_config`
**Library**: GEEFlow
**Atomic action**: Create a GEEFlow ConfigDict for urban growth / built-up area change mapping.
**Includes**: Sentinel-2 (multi-year), DynamicWorld (built class), WSF2015, NasaDEM.

```yaml
arguments:
  labels_path: string (CSV path, required)
  img_width_m:
    type: int
    default: 320
    note: 320m = 32 × 10m pixels at S2 native resolution

  years:
    type: list[int]
    default: [2018, 2020, 2022, 2023]

returns:
  type: ml_collections.ConfigDict

chain_compatibility:
  next: run_dataset_generation()
```

### 16. `tfds_to_geotiff_chips`
**Library**: GEEFlow → rasterio (conversion bridge to geoai)
**Atomic action**: Convert a GEEFlow TFDS dataset to individual GeoTIFF chips for use with geoai.Trainer.
**Use when**: transitioning from GEEFlow dataset generation to geoai custom model training.

```yaml
preconditions:
  - GEEFlow dataset already generated (run_dataset_generation completed)
  - rasterio installed (available in geemap_env)
  - tensorflow_datasets installed

arguments:
  dataset_name:
    type: string (TFDS name:version)
    required: true
    example: "forest_loss:1.0.0"

  data_dir:
    type: string (path)
    required: true

  output_dir:
    type: string (path)
    required: true
    note: Will be created if not exists

  band_prefix:
    type: string
    default: "s2#0/"
    note: "s2#0/ = first S2 time step; s2#1/ = second S2 time step; elevation/ = DEM"

  split:
    type: enum
    values: ["train", "val", "test"]
    default: "train"

  max_chips:
    type: int | None
    default: null
    note: If set, limits number of chips exported (useful for testing)

returns:
  type: int
  description: Number of chips exported

chain_compatibility:
  input: run_dataset_generation() output
  next: geoai.Trainer.train(chip_dir=output_dir)
```

### 17. `run_stats_computation`
**Library**: GEEFlow
**Atomic action**: Compute per-band statistics (mean, std, min, max, etc.) over a generated dataset.
**Use when**: you need normalization constants for model training.

```yaml
arguments:
  dataset_name: string (name only, no version), required
  data_dir: string (path), required
  splits: list[string], default ["train", "val", "test"]
  num_workers: int, default 4

returns:
  type: StatsResult
  fields:
    success: bool
    stats_dir: string (path to stats/ subfolder)
    stats_files: list[string] (JSON paths per band)

chain_compatibility:
  input: run_dataset_generation() output
  next: load_band_stats() for normalization constants
```

---

## Return Type Compatibility Matrix

| Producer → Consumer | step_extract_with_geoai | samgeo_auto_segment | step_review_on_leafmap | step_add_to_arcgis | geoai.Trainer.train |
|---------------------|------------------------|---------------------|----------------------|-------------------|---------------------|
| step_export_gee_composite | ✅ imagery_path | ✅ imagery_path | ✅ imagery_path | — | — |
| step_extract_with_geoai | — | — | ✅ extraction_result | ✅ result | — |
| samgeo_auto_segment | — | — | ✅ extraction_result | ✅ result | — |
| samgeo_segment_prompted | — | — | ✅ extraction_result | ✅ result | — |
| geoai_detect_change | — | — | — | ✅ result["vector_path"] | — |
| tfds_to_geotiff_chips | — | — | — | — | ✅ chip_dir |
| run_stats_computation | — | — | — | — | ✅ normalization |
