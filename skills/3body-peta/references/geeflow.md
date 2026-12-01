# GEEFlow — AI Training Dataset Generation from GEE
# by Google DeepMind | github.com/google-deepmind/geeflow
# License: Apache 2.0

## What is GEEFlow?

GEEFlow generates **large-scale labeled geospatial datasets** from Google Earth Engine,
formatted as TFRecord/TFDS for direct use in AI model training.

**Use GEEFlow when:**
- You need to create a training/validation/test dataset from GEE imagery
- You want to combine multiple satellite sources (S2 + S1 + DEM + land cover) into
  one structured dataset per sample location
- You need reproducible, versioned dataset generation at scale (local → global)
- Your next step is model training (with geoai, TorchGeo, Jeo, etc.)

**DO NOT use GEEFlow for:**
- Interactive visualization → use geemap or leafmap
- Quick analysis or index computation → use geemap + gee_toolkit.py
- Already-prepared imagery inference → use geoai directly
- Desktop GIS workflows → use ArcGIS Pro + arcgis_bridge.py

**Integration position in the pipeline:**
```
GEEFlow (dataset generation) → geoai Trainer (model training) → geoai inference
```

**GEEFlow vs geoai `make_chips()`:**
| | GEEFlow | geoai make_chips |
|--|---------|-----------------|
| Source | GEE (cloud) | Local GeoTIFF files |
| Scale | City → global | Local area |
| Output format | TFRecord/TFDS | GeoTIFF chips |
| Multi-source fusion | ✓ (S1+S2+DEM+DW) | ✗ (one image at a time) |
| Temporal sampling | ✓ (date_ranges) | ✗ |
| Dependencies | TF, JAX, Beam | PyTorch only |

---

## Installation

**⚠ WARNING: GEEFlow has heavy dependencies (TensorFlow, JAX, Apache Beam). Install in a SEPARATE environment from geemap_env.**

```bash
# Create dedicated environment (recommended)
conda create -n geeflow_env python=3.10
conda activate geeflow_env

# Clone and install
git clone https://github.com/google-deepmind/geeflow
cd geeflow
pip install -e .

# Dependencies installed: tensorflow, tensorflow_datasets, jax,
# apache-beam[gcp], ml_collections, earthengine-api, pyproj, utm, shapely
```

**Verify installation:**
```python
import ee
ee.Initialize(project="your-gcp-project-id")
print(ee.String("GeeFlow ready").getInfo())
```

**Environment separation — DO NOT mix:**
```
geemap_env  → geemap, leafmap, samgeo, geoai (Jupyter / ArcGIS Pro)
geeflow_env → geeflow, tensorflow, jax, apache-beam
```

---

## Core Concepts

### 1. Labels (Sample Locations)
A CSV or Parquet file with sample coordinates. Minimum columns: `lat`, `lon`.

```
lat,lon,split
-6.200, 106.816, train
-6.914, 107.610, val
-7.250, 112.750, test
```

### 2. Sources (GEE Data)
Named satellite/data sources pulled for every sample location. Each source produces
a tensor `(T, H, W, C)` — temporal × height × width × channels.

### 3. Config (ml_collections ConfigDict)
Python dict-like objects that define labels + sources. The config IS the dataset
specification — version it in git for reproducibility.

### 4. Date Ranges
Temporal sampling spec: `(start_date, num_months, num_days)`.
```python
# 2 annual samples covering full 2023 and 2024
date_ranges = [("2023-01-01", 12, 0), ("2024-01-01", 12, 0)]

# 4 quarterly samples
date_ranges = [("2023-01-01", 3, 0), ("2023-04-01", 3, 0),
               ("2023-07-01", 3, 0), ("2023-10-01", 3, 0)]
```

### 5. Output: TFDS Dataset
TFRecord files + metadata JSON, loadable as `tf.data.Dataset`.
Used directly with TorchGeo, Jeo, or any TF-based training pipeline.

---

## Data Sources Catalog (ee_data.py)

All sources are classes in `geeflow.ee_data`. Use `utils.get_source_config()` to configure.

### Optical Imagery

| Class | Asset | Bands | Resolution | Notes |
|-------|-------|-------|-----------|-------|
| `Sentinel2(mode="L2A")` | `COPERNICUS/S2_SR_HARMONIZED` | B1–B12, QA60 | 10–60m | **Preferred** — harmonized |
| `Sentinel2(mode="L1C")` | `COPERNICUS/S2_HARMONIZED` | B1–B12, QA10, QA20, QA60 | 10–60m | TOA reflectance |
| `Landsat7(mode="T1_L2")` | `LANDSAT/LE07/C02/T1_L2` | SR_B1–B7, ST_B6, QA_PIXEL | 30m | 1999–2022 |
| `Landsat8(mode="T1")` | `LANDSAT/LC08/C02/T1` | B1–B11, QA_PIXEL | 30m | 2013–present |
| `Landsat9(mode="T1")` | `LANDSAT/LC09/C02/T1` | B1–B11, QA_PIXEL | 30m | 2021–present |
| `NAIP()` | `USDA/NAIP/DOQQ` | R, G, B, N | ~0.6m | US only |
| `Nicfi(mode="asia")` | `projects/planet-nicfi/assets/...` | R, G, B, N | 4.77m | Requires NICFI access |

### SAR Imagery

| Class | Asset | Bands | Resolution | Notes |
|-------|-------|-------|-----------|-------|
| `Sentinel1(mode="IW", pols=("VV","VH"))` | `COPERNICUS/S1_GRD` | VV, VH, angle | 10m | `orbit="asc"/"desc"/"both"` |
| `Alos(mode="yearly")` | `JAXA/ALOS/PALSAR/YEARLY/SAR` | HH, HV, angle, date, qa | 25m | Annual composites |
| `Alos(mode="yearly_v2")` | `JAXA/ALOS/PALSAR/YEARLY/SAR_EPOCH` | HH, HV | 25m | Epoch-based |

### Land Cover & Vegetation

| Class | Asset | Bands | Resolution | Notes |
|-------|-------|-------|-----------|-------|
| `DynamicWorld()` | `GOOGLE/DYNAMICWORLD/V1` | water, trees, grass, crops, etc. | 10m | Near-real-time |
| `Hansen(mode="2022_v1_10")` | `UMD/hansen/global_forest_change_2022_v1_10` | treecover2000, loss, lossyear, gain | 30m | Forest loss |
| `Hansen(mode="2024")` | `projects/glad/GFC/2024/...` | same | 30m | Latest version |
| `LandCover(mode="barren")` | `projects/sat-io/open-datasets/...` | varies | varies | 12 class options |
| `WorldCover()` | ESA WorldCover | see GEE | 10m | Via CustomImage |
| `TreeCoverLossDueToFire()` | users/sashatyu/... | annual fire loss bands | 30m | 2001–2022 |
| `ModisTerraVeg(mode="250m")` | `MODIS/061/MOD13Q1` | NDVI, EVI, QA | 250m | 16-day composite |

### Environmental & Ecological

| Class | Asset | Bands | Resolution | Notes |
|-------|-------|-------|-----------|-------|
| `ModisSurfRefl(mode="8d-500m-7b")` | `MODIS/061/MOD09A1` | sur_refl_b01–07, QA | 500m | 8-day composite |
| `ModisGPP()` | `MODIS/061/MOD17A2H` | Gpp, PsnNet, QC | 500m | 8-day GPP |
| `ModisET()` | `MODIS/061/MOD16A2` | ET, LE, PET, QC | 500m | Evapotranspiration |
| `ModisBurn()` | `MODIS/061/MCD64A1` | BurnDate, QA | 500m | Monthly burn area |
| `ModisFire(mode="8-day")` | `MODIS/061/MOD14A2` | MaxFRP, FireMask | 1km | Fire thermal anomalies |
| `FIRMS(mode="daily")` | `FIRMS` | see GEE | 375/1000m | Fire info system |

### Population & Built Environment

| Class | Asset | Bands | Resolution | Notes |
|-------|-------|-------|-----------|-------|
| `WorldPop()` | WorldPop | population | 100m | Via CustomImage |
| `GHSPop()` | GHS Population Grid | population_count | varies | Built-up/population |
| `WSF2015()` | `DLR/WSF/WSF2015/v1` | settlement | 10m | World Settlement Footprint |
| `CIESIN()` | gridded population | population | varies | |

### Elevation & Terrain

| Class | Asset | Bands | Resolution | Notes |
|-------|-------|-------|-----------|-------|
| `NasaDem()` | `NASA/NASADEM_HGT/001` | elevation, slope, aspect | 30m | SRTM-based |
| `CopDem()` | Copernicus DEM | elevation | 30m | More accurate than SRTM |
| `FABDEM()` | FABDEM | elevation, slope, aspect | 30m | Forest-corrected DEM |

### Custom Sources

```python
# Any GEE ImageCollection
sources.custom_ic = utils.get_source_config("CustomIC", "ic")
sources.custom_ic.kw.asset_name = "YOUR_ASSET_ID_HERE"
sources.custom_ic.scale = 10
sources.custom_ic.select = ["band1", "band2"]

# Any GEE Image
sources.custom_im = utils.get_source_config("CustomImage", "im")
sources.custom_im.kw.asset_name = "YOUR_ASSET_ID_HERE"
sources.custom_im.scale = 30

# Any GEE FeatureCollection
sources.custom_fc = utils.get_source_config("CustomFC", "fc")
sources.custom_fc.kw.asset_name = "YOUR_FEATURE_COLLECTION_ASSET_ID"
sources.custom_fc.select = ["attribute_name"]
```

---

## Cloud Masking Methods (Sentinel-2)

Three methods available, select based on quality vs speed trade-off:

```python
from geeflow import ee_data

# Method 1: QA60 band (fastest, official GEE method)
# Best for: large areas, quick datasets. Least accurate.
c.s2.sampling_kw.cloud_mask_fn = ee_data.Sentinel2.im_cloud_mask

# Method 2: Cloud Score+ (recommended default)
# Best for: balanced quality and performance
c.s2.sampling_kw.cloud_mask_fn = ee_data.Sentinel2.im_cloud_score_plus_mask
# Optional: adjust threshold (default 40 = 40% cloud probability threshold)
# c.s2.sampling_kw.cloud_mask_fn = functools.partial(
#     ee_data.Sentinel2.im_cloud_score_plus_mask, cloud_prob_min=65)

# Method 3: CDI + cloud probability (most accurate, slowest)
# Best for: high-quality research datasets, requires add_cloud_probability_band
c.s2.sampling_kw.cloud_mask_fn = ee_data.Sentinel2.im_cloud_mask2
```

---

## Complete Configuration Examples

### Example 1 — Minimal (S2 + Elevation for land cover training)

```python
from geeflow import ee_data, utils, times
from ml_collections import config_dict as cd

def get_config():
    config = cd.ConfigDict()

    # --- LABELS ---
    config.labels = cd.ConfigDict()
    config.labels.path = r"C:\GIS\data\sample_locations.csv"  # lat, lon, split columns
    config.labels.img_width_m = 256        # 256m × 256m patches
    config.labels.max_cell_size_m = 10     # Reference resolution (pixel size)
    config.labels.meta_keys = ("lat", "lon", "split")

    # --- SOURCES ---
    config.sources = cd.ConfigDict()

    # Sentinel-2: annual composite
    config.sources.s2 = utils.get_source_config("Sentinel2", "filter_by_cloud_percentage")
    config.sources.s2.scale = 10
    config.sources.s2.select = ["B2", "B3", "B4", "B8"]       # Blue, Green, Red, NIR
    config.sources.s2.kw.mode = "L2A"
    config.sources.s2.out_kw.percentage = 50                   # Max 50% cloud cover
    config.sources.s2.sampling_kw.reduce_fn = "median"
    config.sources.s2.sampling_kw.cloud_mask_fn = ee_data.Sentinel2.im_cloud_score_plus_mask
    config.sources.s2.date_ranges = [("2023-01-01", 12, 0)]    # Full year 2023

    # NasaDEM: terrain
    config.sources.elevation = utils.get_source_config("NasaDem", "im")
    config.sources.elevation.scale = 30
    config.sources.elevation.select = ("elevation", "slope", "aspect")

    return config
```

### Example 2 — Multi-temporal, Multi-source (Forest loss analysis)

```python
from geeflow import ee_data, utils, times
from ml_collections import config_dict as cd

def get_config():
    config = cd.ConfigDict()

    config.labels = cd.ConfigDict()
    config.labels.path = r"C:\GIS\data\forest_sample_points.csv"
    config.labels.img_width_m = 480     # 480m patches (16 × 30m pixels)
    config.labels.max_cell_size_m = 30
    config.labels.meta_keys = ("lat", "lon", "split", "forest_class")

    config.sources = cd.ConfigDict()

    # Multi-year Sentinel-2 (3 annual composites)
    config.sources.s2 = utils.get_source_config("Sentinel2", "filter_by_cloud_percentage")
    config.sources.s2.scale = 10
    config.sources.s2.select = ["B3", "B4", "B8", "B11"]      # Green, Red, NIR, SWIR1
    config.sources.s2.kw.mode = "L2A"
    config.sources.s2.out_kw.percentage = 50
    config.sources.s2.sampling_kw.reduce_fn = "median"
    config.sources.s2.sampling_kw.cloud_mask_fn = ee_data.Sentinel2.im_cloud_score_plus_mask
    config.sources.s2.date_ranges = [
        ("2019-01-01", 12, 0),   # 2019 composite
        ("2021-01-01", 12, 0),   # 2021 composite
        ("2023-01-01", 12, 0),   # 2023 composite
    ]

    # Sentinel-1 SAR (cloud-independent, 2 seasonal composites)
    config.sources.s1 = utils.get_source_config("Sentinel1", "ic")
    config.sources.s1.scale = 10
    config.sources.s1.kw = {"mode": "IW", "pols": ("VV", "VH"), "orbit": "both"}
    config.sources.s1.sampling_kw.reduce_fn = "mean"
    config.sources.s1.date_ranges = [
        ("2023-01-01", 6, 0),    # Dry season (Jan–Jun)
        ("2023-07-01", 6, 0),    # Wet season (Jul–Dec)
    ]

    # Hansen Global Forest Change
    config.sources.hansen = utils.get_source_config("Hansen", "im")
    config.sources.hansen.scale = 30
    config.sources.hansen.kw.mode = "2022_v1_10"
    config.sources.hansen.select = ["treecover2000", "loss", "lossyear", "gain"]

    # DynamicWorld land cover
    config.sources.dw = utils.get_source_config("DynamicWorld", "ic")
    config.sources.dw.scale = 10
    config.sources.dw.select = ["trees", "shrub_and_scrub", "crops", "built"]
    config.sources.dw.sampling_kw.reduce_fn = "mean"
    config.sources.dw.date_ranges = [("2023-01-01", 12, 0)]

    # Elevation
    config.sources.dem = utils.get_source_config("NasaDem", "im")
    config.sources.dem.scale = 30
    config.sources.dem.select = ("elevation", "slope")

    return config
```

### Example 3 — CCDC for Long-Term Change Detection

```python
# CCDC: Continuous Change Detection and Classification
# Provides pixel-wise time series breakpoints and segment models
config.sources.ccdc = utils.get_source_config("CCDC", "ic")
config.sources.ccdc.kw.asset_name = "YOUR_PRECOMPUTED_CCDC_ASSET"
config.sources.ccdc.select = ["S2_B3", "S2_B4", "S2_B8"]
config.sources.ccdc.format_config = {
    "from": 2018, "to": 2023,           # Year range
    "year_selection": [1, 1, 1, 1, 1, 1]  # All years selected
}
```

---

## Running the Pipeline

### Step 1 — Generate dataset (local, parallel)

```bash
# Activate geeflow_env first
conda activate geeflow_env

export OUTDIR="C:/GIS/outputs/tfds"
export EE_PROJECT="your-gcp-project-id"
export CONFIG_PATH="path/to/your_config.py"

python -m geeflow.export_beam_tfds \
  --config_path=$CONFIG_PATH \
  --tfds_name=my_dataset:1.0.0 \
  --output_dir=$OUTDIR \
  --logtostderr \
  --running_mode=direct \
  --splits=train,val,test \
  --ee_project=$EE_PROJECT \
  --file_format="tfrecord" \
  -- \
  --direct_num_workers=4 \
  --direct_running_mode=multi_threading
```

**Config path syntax:**
```bash
# Basic config
--config_path=configs/public/demo.py

# With overrides (key=value pairs after colon)
--config_path=configs/public/demo.py:labels_path=data/my_labels.csv,num=1000

# Pass multiple overrides
--config_path=my_config.py:scale=10,for_inference=True
```

### Step 2 — Compute band statistics

```bash
python -m geeflow.stats.compute_stats_beam \
  --tfds_name=my_dataset \
  --split=test,train,val \
  --data_dir=$OUTDIR \
  -- \
  --direct_num_workers=4 \
  --direct_running_mode=multi_threading \
  --no_pipeline_type_check
```

### Step 3 — Load in Python for training

```python
import tensorflow_datasets as tfds

# Load the dataset
ds = tfds.load("my_dataset", data_dir=r"C:\GIS\outputs\tfds",
               split="train", shuffle_files=True)

# Inspect a sample
sample = next(iter(ds))
print({k: v.shape for k, v in sample.items()})
# Example: {'s2#0/B4': (24, 24, 1), 's2#1/B4': (24, 24, 1), 'elevation/elevation': (8, 8, 1)}

# Use with PyTorch via TorchGeo or convert manually
import numpy as np
for batch in ds.take(1):
    s2_2023 = np.array(batch["s2#0/B4"])   # Year 0 (2023 composite)
    elevation = np.array(batch["elevation/elevation"])
```

---

## Dataset Versioning

Use Semantic Versioning: `{LABELS_VERSION}.{SOURCES_VERSION}.{OTHERS}`

```bash
# Initial dataset
--tfds_name=forest_loss:1.0.0

# Updated labels (new sample locations)
--tfds_name=forest_loss:2.0.0

# Updated sources (added S1, changed S2 date ranges)
--tfds_name=forest_loss:2.1.0

# Changed internal processing (same labels and sources config)
--tfds_name=forest_loss:2.1.1
```

Keep a `CHANGELOG.md` or version notes inside your config file's docstring.

---

## Dataset Output Structure

```
output_dir/
└── my_dataset/
    └── 1.0.0/
        ├── dataset_info.json          ← Schema and metadata
        ├── features.json              ← Band/channel structure
        ├── my_dataset-train.tfrecord-00000-of-00004
        ├── my_dataset-train.tfrecord-00001-of-00004
        ├── ...
        ├── my_dataset-val.tfrecord-00000-of-00001
        ├── my_dataset-test.tfrecord-00000-of-00001
        └── stats/                     ← After compute_stats_beam
            ├── train_s2_band_1.json   ← Per-band statistics
            ├── train_elevation_band_0.json
            └── ...
```

**Band statistics JSON keys:**
`mean`, `std`, `min`, `max`, `median`, `mode`, `sum`, `n`, `bins_iqr`, `bins_mad`

---

## Sampling Algorithms

| Algorithm | Used For | Aggregation |
|-----------|---------|-------------|
| `ic_sample_date_ranges` | Most image collections (S1, S2, Landsat, MODIS) | Composite per date_range |
| `ic_sample` | NICFI, NAIP — fixed IC without dates | Direct sampling |
| `sample_roi` | Static images (NasaDEM, Hansen, WorldCover) | Single image |
| `get_ccdc` | CCDC precomputed change models | Model coefficients |
| `fc_get` | FeatureCollections (Countries, boundaries) | Property extraction |
| `fc_to_image` | FeatureCollection rasterized to image | Raster from FC |

---

## Performance Guide

| Scale | Samples | Workers | Est. Time | Notes |
|-------|---------|---------|-----------|-------|
| Local test | 10–100 | 4 | 1–5 min | Use `num_max_samples=10` in labels config |
| Regional | 1,000–10,000 | 8 | 30–120 min | Local parallel Beam |
| Country-scale | 50,000+ | 16+ | 2–8 hrs | Consider GCP Dataflow runner |
| Global | 500,000+ | N/A | Days | Requires GCP Dataflow, GCS bucket |

**GCP Dataflow runner (for large datasets):**
```bash
python -m geeflow.export_beam_tfds \
  --config_path=my_config.py \
  --tfds_name=global_dataset:1.0.0 \
  --output_dir=gs://your-bucket/tfds \
  --ee_project=$EE_PROJECT \
  --running_mode=dataflow \
  -- \
  --project=$EE_PROJECT \
  --region=us-central1 \
  --temp_location=gs://your-bucket/temp \
  --worker_machine_type=n1-highmem-16 \
  --num_workers=32
```

---

## Integration with geoai (Full AI Pipeline)

```
Step 1: Design sample locations → CSV with lat/lon/split
Step 2: Run GEEFlow → TFRecord dataset
Step 3: Convert to GeoTIFF chips (for geoai compatibility)
Step 4: Run geoai.Trainer → trained .pt model
Step 5: Run geoai inference on new imagery
Step 6: Visualize with leafmap / add to ArcGIS Pro
```

**Convert TFDS to GeoTIFF chips for geoai:**
```python
import tensorflow_datasets as tfds
import numpy as np
import rasterio
import os

def tfds_to_geotiff_chips(
    tfds_name: str,
    data_dir: str,
    output_dir: str,
    split: str = "train"
):
    """Converts GEEFlow TFDS dataset to GeoTIFF chips for geoai training."""
    os.makedirs(output_dir, exist_ok=True)
    ds = tfds.load(tfds_name, data_dir=data_dir, split=split)

    for i, sample in enumerate(ds):
        # Stack all S2 bands for first time step
        bands = [np.array(sample[k]).squeeze()
                 for k in sorted(sample.keys())
                 if k.startswith("s2#0/")]
        img = np.stack(bands, axis=-1)    # (H, W, C)

        # Write as GeoTIFF (basic, without CRS)
        chip_path = os.path.join(output_dir, f"chip_{i:06d}.tif")
        with rasterio.open(
            chip_path, "w", driver="GTiff",
            height=img.shape[0], width=img.shape[1],
            count=img.shape[2], dtype="float32"
        ) as dst:
            for c in range(img.shape[2]):
                dst.write(img[:, :, c], c + 1)

    print(f"✓ Exported {i+1} chips to {output_dir}")
```

---

## Error Recovery

| Error | Cause | Fix |
|-------|-------|-----|
| `ModuleNotFoundError: ml_collections` | Wrong env | Activate `geeflow_env`, not `geemap_env` |
| `ModuleNotFoundError: tensorflow` | Wrong env | Same — GEEFlow needs TF |
| `EEException: Asset not found` | Wrong asset ID or no access | Check asset ID in GEE Code Editor |
| `EEException: Computation timed out` | Region too large | Reduce `img_width_m` or use Dataflow |
| Empty dataset (`0 examples`) | `filterBounds` filtered everything | Check lat/lon in CSV; verify AOI |
| `KeyError: lat/lon` | Missing columns in CSV | Ensure CSV has `lat` and `lon` columns |
| `ValueError: Some meta_keys not in data columns` | `meta_keys` lists a column not in CSV | Fix `meta_keys` list or add column to CSV |
| `CUDA out of memory` | Not applicable (GEEFlow runs on GEE, not GPU) | N/A |
| `apache_beam error` | Beam version mismatch | Pin `apache-beam==2.53.0` |
| Statistics file not created | Forgot to run `compute_stats_beam` | Run Step 2 from pipeline above |

---

## Practical Labels CSV Template

Save as `sample_locations.csv`:

```csv
lat,lon,split
-6.2088,106.8456,train
-6.9175,107.6191,train
-7.2458,112.7378,train
-8.6500,115.2167,val
-3.7172,128.1857,test
```

**Auto-splitting (no split column):**
If `split` column is absent, GEEFlow will automatically split using geographically
separate S2 cells. Add `split` to `meta_keys` to include it in the output samples.

---

## Quick Reference — Config Pattern

```python
# Minimal config structure
import ml_collections as mlc
from geeflow import ee_data, utils

config = mlc.ConfigDict()

# Labels
config.labels.path = "path/to/locations.csv"
config.labels.img_width_m = 256        # Patch size in meters
config.labels.max_cell_size_m = 10     # Finest resolution needed
config.labels.meta_keys = ("lat", "lon", "split")

# One source (add more as needed)
config.sources.s2 = utils.get_source_config("Sentinel2", "filter_by_cloud_percentage")
config.sources.s2.scale = 10
config.sources.s2.select = ["B2", "B3", "B4", "B8"]
config.sources.s2.kw.mode = "L2A"
config.sources.s2.out_kw.percentage = 50
config.sources.s2.sampling_kw.reduce_fn = "median"
config.sources.s2.sampling_kw.cloud_mask_fn = ee_data.Sentinel2.im_cloud_score_plus_mask
config.sources.s2.date_ranges = [("2023-01-01", 12, 0)]
```
