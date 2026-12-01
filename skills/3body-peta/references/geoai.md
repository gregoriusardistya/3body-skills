# geoai — Deep Learning AI for Geospatial Data
# by opengeos | github.com/opengeos/geoai | opengeoai.org

## What is geoai?

geoai integrates PyTorch-based deep learning with geospatial workflows.
Where samgeo uses SAM's zero-shot foundation model, geoai provides:
- **Pre-trained task-specific models** for buildings, roads, land cover, solar panels, etc.
- **Transfer learning** — fine-tune models on your own data in a few lines
- **Full training pipelines** — chip generation, augmentation, training, inference, export
- **Change detection** — multi-temporal AI-based change analysis
- **Object detection** — cars, ships, planes in aerial imagery

**Use geoai when:**
- You need production-quality building footprints or land cover maps
- You have labeled training data and want to fine-tune for your area
- You need to detect specific objects at scale (not just segment everything)
- You need change detection between two time periods

**Package install name**: `geoai-py` (pip) / `geoai` (conda)
**Import name**: `import geoai`
**Documentation**: opengeoai.org
**Frameworks**: PyTorch, HuggingFace Transformers, torchgeo, segmentation_models_pytorch

---

## Installation

```bash
# Standard install
pip install geoai-py

# With GPU support (check torch compatibility first)
pip install geoai-py torch torchvision --index-url https://download.pytorch.org/whl/cu118

# Conda (recommended for GPU environments)
conda install -c conda-forge geoai
# or with mamba (faster)
mamba install -c conda-forge geoai

# ArcGIS Pro cloned environment
pip install geoai-py --break-system-packages
```

**GPU check:**
```python
import torch
print(torch.cuda.is_available())       # True = GPU active
print(torch.cuda.get_device_name(0))   # Your GPU model
# geoai auto-selects GPU if available — no manual device setting needed
```

---

## Data Download

geoai can download Sentinel-2, Landsat, and NAIP (US) imagery directly:

```python
import geoai

# --- CHANGE THESE ---
BBOX        = [106.0, -7.5, 107.5, -6.0]    # [xmin, ymin, xmax, ymax]
START_DATE  = "2024-06-01"
END_DATE    = "2024-09-30"
OUTPUT_DIR  = r"C:\GIS\data\downloads"
# --------------------

# Download Sentinel-2 imagery
geoai.download_sentinel2(
    bbox=BBOX,
    start_date=START_DATE,
    end_date=END_DATE,
    output_dir=OUTPUT_DIR,
    max_cloud_cover=10,      # Max cloud cover %
    bands=["B02", "B03", "B04", "B08"]   # Blue, Green, Red, NIR
)

# Download Landsat 8/9
geoai.download_landsat(
    bbox=BBOX,
    start_date=START_DATE,
    end_date=END_DATE,
    output_dir=OUTPUT_DIR,
    collection="landsat-c2-l2"   # Collection 2 Level-2 (surface reflectance)
)

# Download NAIP (US only, ~60cm resolution)
geoai.download_naip(
    bbox=BBOX,       # Must be within CONUS
    year=2023,
    output_dir=OUTPUT_DIR
)
```

---

## Workflow 1 — Building Footprint Extraction

Extract building footprints from any satellite/aerial imagery. Pre-trained model included.

```python
import geoai

# --- CHANGE THESE ---
IMAGE_PATH  = r"C:\GIS\data\imagery_jakarta.tif"    # Input GeoTIFF
OUTPUT_DIR  = r"C:\GIS\outputs\buildings"
# --------------------

import os
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Initialize building extractor
extractor = geoai.BuildingExtractor()

# Run inference
results = extractor.extract(
    image_path=IMAGE_PATH,
    output_dir=OUTPUT_DIR,
    tile_size=512,           # Tile size for processing (larger = more VRAM)
    overlap=64,              # Tile overlap to avoid edge artifacts
    min_area=20,             # Minimum building area in square meters
    simplify=True            # Simplify polygon edges
)

# Export to vector
extractor.save_vector(
    results,
    output_path=os.path.join(OUTPUT_DIR, "buildings.gpkg"),
    format="gpkg"   # "gpkg", "shp", "geojson", "parquet"
)

print(f"✓ Extracted {len(results)} buildings")
print(f"✓ Saved: {os.path.join(OUTPUT_DIR, 'buildings.gpkg')}")
```

---

## Workflow 2 — Land Cover / Land Use Classification

```python
import geoai

# --- CHANGE THESE ---
IMAGE_PATH  = r"C:\GIS\data\sentinel2_composite.tif"
OUTPUT_DIR  = r"C:\GIS\outputs\landcover"
# --------------------

import os
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Initialize land cover classifier
classifier = geoai.LandCoverClassifier()

# Available pre-trained models:
# "dynamic_world"   → 9-class (matches Google Dynamic World labels)
# "esa_worldcover"  → 11-class (matches ESA WorldCover labels)
# "custom"          → Your own trained model

# Run classification
pred_path = classifier.classify(
    image_path=IMAGE_PATH,
    output_dir=OUTPUT_DIR,
    model="dynamic_world",
    tile_size=512,
    overlap=64
)

print(f"✓ Classification saved: {pred_path}")

# Visualize with leafmap
import leafmap
DW_PALETTE = ["#419bdf","#397d49","#88b053","#7a87c6",
              "#e49635","#dfc35a","#c4281b","#a59b8f","#b39fe1"]
m = leafmap.Map()
m.add_raster(pred_path, colormap=None, layer_name="Land Cover")
m
```

---

## Workflow 3 — Change Detection (Multi-Temporal AI)

Detect what changed between two images using deep learning — more accurate than simple subtraction.

```python
import geoai

# --- CHANGE THESE ---
IMAGE_BEFORE = r"C:\GIS\data\sentinel2_2020.tif"
IMAGE_AFTER  = r"C:\GIS\data\sentinel2_2024.tif"
OUTPUT_DIR   = r"C:\GIS\outputs\change"
# --------------------

import os
os.makedirs(OUTPUT_DIR, exist_ok=True)

# AI-based change detection
detector = geoai.ChangeDetector()

change_map = detector.detect(
    image_before=IMAGE_BEFORE,
    image_after=IMAGE_AFTER,
    output_dir=OUTPUT_DIR,
    model="binary",          # "binary" = change/no-change, "semantic" = type of change
    threshold=0.5            # Probability threshold for change
)

# Export to vector (changed areas as polygons)
detector.save_vector(
    change_map,
    output_path=os.path.join(OUTPUT_DIR, "changed_areas.gpkg"),
    min_area=100   # Minimum changed area in square meters
)

print(f"✓ Change map: {change_map}")
```

---

## Workflow 4 — Object Detection (Cars, Ships, Solar Panels)

```python
import geoai

# --- CHANGE THESE ---
IMAGE_PATH = r"C:\GIS\data\aerial_surabaya.tif"    # Needs ~30cm or finer resolution
OUTPUT_DIR = r"C:\GIS\outputs\objects"
TARGET     = "car"    # "car" | "ship" | "solar_panel" | "airplane"
# --------------------

import os
os.makedirs(OUTPUT_DIR, exist_ok=True)

detector = geoai.ObjectDetector(target=TARGET)

detections = detector.detect(
    image_path=IMAGE_PATH,
    output_dir=OUTPUT_DIR,
    confidence_threshold=0.5,    # 0–1, higher = fewer but more confident detections
    nms_threshold=0.3            # Non-maximum suppression (removes duplicate boxes)
)

detector.save_vector(
    detections,
    output_path=os.path.join(OUTPUT_DIR, f"{TARGET}_detections.gpkg")
)

count = len(detections)
print(f"✓ Detected {count} {TARGET}s")
```

---

## Workflow 5 — Custom Model Training

When pre-trained models don't fit your area or land cover types:

```python
import geoai
import os

# --- CHANGE THESE ---
IMAGERY_DIR  = r"C:\GIS\data\training_imagery"    # Folder of GeoTIFF images
LABELS_DIR   = r"C:\GIS\data\training_labels"     # Folder of label GeoTIFFs or shapefiles
OUTPUT_DIR   = r"C:\GIS\outputs\custom_model"
NUM_CLASSES  = 5      # Number of land cover classes
EPOCHS       = 50     # Training epochs (start with 20–50)
# --------------------

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Step 1: Generate image chips from full scenes
chip_dir = os.path.join(OUTPUT_DIR, "chips")
geoai.make_chips(
    imagery_dir=IMAGERY_DIR,
    labels_dir=LABELS_DIR,
    output_dir=chip_dir,
    chip_size=256,      # 256×256 pixel chips
    overlap=0.1,        # 10% overlap between chips
    augment=True        # Data augmentation (flips, rotations)
)

# Step 2: Train the model
trainer = geoai.Trainer(
    task="segmentation",       # "segmentation" | "detection" | "classification"
    architecture="unet",       # "unet" | "deeplabv3" | "fpn"
    encoder="resnet50",        # Feature extractor backbone
    num_classes=NUM_CLASSES,
    pretrained=True            # Start from ImageNet weights (transfer learning)
)

trainer.train(
    chip_dir=chip_dir,
    output_dir=OUTPUT_DIR,
    epochs=EPOCHS,
    batch_size=8,          # Reduce if CUDA out of memory
    learning_rate=1e-4,
    val_split=0.2          # 20% validation
)

# Step 3: Evaluate
metrics = trainer.evaluate()
print(f"✓ mIoU: {metrics['miou']:.3f}")
print(f"✓ OA:   {metrics['overall_accuracy']:.3f}")

# Step 4: Save model
model_path = os.path.join(OUTPUT_DIR, "model.pt")
trainer.save(model_path)
print(f"✓ Model saved: {model_path}")
```

### Load and apply saved model
```python
# Load a previously trained model
trainer = geoai.Trainer.load(model_path)

results = trainer.predict(
    image_path=r"C:\GIS\data\new_imagery.tif",
    output_dir=r"C:\GIS\outputs\predictions",
    tile_size=512
)
```

---

## Workflow 6 — Dataset Preparation (Image Chips)

For training custom models or fine-tuning:

```python
import geoai

# From a single large GeoTIFF + label file
geoai.make_chips(
    image_path=r"C:\GIS\data\large_scene.tif",
    label_path=r"C:\GIS\data\land_cover_labels.tif",   # Raster labels
    output_dir=r"C:\GIS\data\chips",
    chip_size=256,
    stride=128,        # Step between chips (128 = 50% overlap)
    augment=True,
    format="tif"       # "tif" or "png"
)

# From vector labels (shapefile → rasterize → chip)
geoai.make_chips_from_vector(
    image_path=r"C:\GIS\data\imagery.tif",
    vector_path=r"C:\GIS\data\building_labels.gpkg",
    attribute="class_id",   # Column with class IDs
    output_dir=r"C:\GIS\data\chips",
    chip_size=256
)
```

---

## Integration with geemap (GEE → geoai Pipeline)

```python
import ee
import geemap
import geoai

# Step 1: Get imagery from GEE
ee.Initialize(project="your-project-id")
aoi = geemap.geocode("Semarang, Indonesia").geometry()

s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
      .filterDate("2024-01-01", "2024-12-31")
      .filterBounds(aoi)
      .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 10))
      .median()
      .select(["B2", "B3", "B4", "B8"])   # Blue, Green, Red, NIR
      .clip(aoi))

geemap.ee_export_image(s2, filename=r"C:\GIS\data\s2_semarang.tif",
                        scale=10, region=aoi)

# Step 2: Run geoai building extraction on the export
extractor = geoai.BuildingExtractor()
results = extractor.extract(
    image_path=r"C:\GIS\data\s2_semarang.tif",
    output_dir=r"C:\GIS\outputs\semarang_buildings"
)
extractor.save_vector(results, r"C:\GIS\outputs\semarang_buildings\buildings.gpkg")
```

---

## Integration with samgeo

Use geoai for pre-trained model inference, samgeo for zero-shot segmentation:

```python
# Rule of thumb:
# → geoai: you know WHAT you want to extract (buildings, land cover)
# → samgeo: you want to segment ANYTHING in the image without training
# → samgeo LangSAM: you can describe it in text ("buildings", "roads")

# geoai + samgeo combined: use geoai for coarse classification,
# then samgeo for precise boundary delineation

import geoai
from samgeo import SamGeo2

# Step 1: geoai detects building regions
extractor = geoai.BuildingExtractor()
results = extractor.extract(image_path=..., output_dir=...)

# Step 2: samgeo refines boundaries using SAM2 point prompts
# (Use building centroids from geoai as point prompts for samgeo)
```

---

## ArcGIS Pro Integration

```python
import geoai
import arcpy
import os

# --- CHANGE THESE ---
IMAGE_PATH = r"C:\GIS\data\imagery.tif"
OUTPUT_DIR = r"C:\GIS\outputs"
# --------------------

# Run building extraction
extractor = geoai.BuildingExtractor()
results = extractor.extract(IMAGE_PATH, OUTPUT_DIR)
vector_path = os.path.join(OUTPUT_DIR, "buildings.gpkg")
extractor.save_vector(results, vector_path)

# Auto-add to ArcGIS Pro active map
aprx = arcpy.mp.ArcGISProject("CURRENT")
m = aprx.activeMap
m.addDataFromPath(vector_path)
print("✓ Buildings added to ArcGIS Pro map")
```

---

## Performance Guide

| Task | Image Size | GPU | Time |
|------|-----------|-----|------|
| Building extraction | 4km×4km @10m | GPU 8GB | ~2 min |
| Building extraction | 4km×4km @10m | CPU | ~20 min |
| Land cover classification | 10km×10km @10m | GPU 8GB | ~5 min |
| Change detection | 5km×5km @10m | GPU 8GB | ~3 min |
| Model training (50 epochs) | 1000 chips @256px | GPU 8GB | ~30 min |

**VRAM management:**
```python
# Reduce batch_size or tile_size if CUDA out of memory
extractor = geoai.BuildingExtractor()
results = extractor.extract(IMAGE_PATH, OUTPUT_DIR,
                             tile_size=256,    # Reduce from 512
                             batch_size=2)     # Reduce from 8
```

---

## Pre-trained Model Summary

| Model | Input | Output | Notes |
|-------|-------|--------|-------|
| `BuildingExtractor` | Any optical satellite | Building polygons | Works at 10–60cm/px |
| `LandCoverClassifier("dynamic_world")` | Sentinel-2 RGB+NIR | 9-class map | Best with S2 |
| `LandCoverClassifier("esa_worldcover")` | Sentinel-2 | 11-class map | More detailed |
| `ChangeDetector("binary")` | 2× optical | Change mask | Any sensor pair |
| `ObjectDetector("car")` | Aerial <1m/px | Car bounding boxes | Needs high-res |
| `ObjectDetector("solar_panel")` | Aerial <0.3m/px | Solar panel polygons | Rooftop scale |
| `ObjectDetector("ship")` | SAR or optical | Ship bounding boxes | Port monitoring |

---

## Error Recovery

| Error | Cause | Fix |
|-------|-------|-----|
| `CUDA out of memory` | GPU VRAM exceeded | Reduce `tile_size` or `batch_size` |
| `ModuleNotFoundError: torch` | PyTorch not installed | `pip install torch torchvision` |
| `No module named geoai` | Wrong package name | `pip install geoai-py` (note: not `geoai`) |
| Empty predictions | Low-contrast imagery | Adjust `confidence_threshold` lower |
| CRS mismatch on export | Image has no CRS | Reproject source image first with `gdalwarp` |
| `FileNotFoundError` on chips | Output dir missing | `os.makedirs(OUTPUT_DIR, exist_ok=True)` |
| Slow inference | CPU mode | Check `torch.cuda.is_available()`, reinstall CUDA torch |
