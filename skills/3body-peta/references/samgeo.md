# samgeo — Segment Anything Model for Geospatial Analysis
# segment-geospatial by opengeos | github.com/opengeos/segment-geospatial

## What is samgeo?

samgeo wraps Meta's Segment Anything Model (SAM) for geospatial satellite and aerial imagery.
It can segment any object in a satellite image — buildings, fields, roads, water bodies, trees —
with zero training required. You describe what you want (or click a point/draw a box),
and SAM segments it precisely with georeferenced output.

**Key advantage over traditional classification**: SAM delineates object boundaries, not pixel classes.
You get individual building polygons, not a "built-up" class raster.

**Package name on PyPI**: `segment-geospatial`
**Import name**: `from samgeo import SamGeo` OR `from samgeo import SamGeo2, LangSAM`
**Documentation**: samgeo.gishub.org
**Citation**: Wu & Osco (2023), JOSS, DOI: 10.21105/joss.05663

---

## Model Versions

| Version | Class | Model Size | Best For | Notes |
|---------|-------|-----------|----------|-------|
| SAM 1 | `SamGeo` | vit_h (2.4GB), vit_l (1.2GB), vit_b (375MB) | General segmentation | Original Meta SAM |
| SAM 2 | `SamGeo2` | tiny→large | Better accuracy + video | Recommended for new work |
| SAM 3 | `SamGeo2` (sam3 flag) | tiny→large | Highest quality | Windows needs special install |
| LangSAM | `LangSAM` | vit_h + GroundingDINO | Text-prompted segmentation | "segment all buildings" |
| FastSAM | via extra | Lightweight CNN | Speed-critical workflows | Less accurate |

---

## Installation

```bash
# SAM 2 (recommended — best balance of speed and quality)
pip install "segment-geospatial[samgeo2]"

# SAM 3 (highest quality; Windows needs pixi)
pip install "segment-geospatial[samgeo3]"

# Text prompts (LangSAM = SAM + GroundingDINO)
pip install "segment-geospatial[text]"

# Everything
pip install "segment-geospatial[all]"

# Conda (GPU support explicit)
conda install -c conda-forge segment-geospatial "pytorch=*=cuda*"

# ArcGIS Pro cloned environment
pip install "segment-geospatial[samgeo2]" --break-system-packages
```

**GPU check:**
```python
import torch
print(torch.cuda.is_available())        # True = GPU available
print(torch.cuda.get_device_name(0))    # GPU name
# Minimum 8GB VRAM for large images. CPU works but is ~10x slower.
```

---

## Core Workflow Pattern

```
Satellite image (GeoTIFF)
        ↓
  SamGeo / SamGeo2 / LangSAM
        ↓ (segmentation)
  Binary or labeled raster mask (GeoTIFF)
        ↓ (vectorization)
  Shapefile / GeoPackage / GeoJSON
        ↓
  ArcGIS Pro / QGIS / geemap
```

---

## Class 1: SamGeo (SAM v1)

```python
from samgeo import SamGeo

# Initialize
sam = SamGeo(
    model_type="vit_h",         # vit_h (best), vit_l (fast), vit_b (fastest)
    automatic=True,             # True = auto; False = prompt mode
    device=None,                # None = auto-detect GPU/CPU
    checkpoint_dir="~/.cache/samgeo"
)
```

### Automatic segmentation (no prompts needed)
```python
# Load your satellite image
image_path = r"C:\GIS\data\imagery_jakarta.tif"
output_mask = r"C:\GIS\outputs\segments.tif"
output_vector = r"C:\GIS\outputs\segments.gpkg"

# Segment everything in the image
sam.generate(
    source=image_path,
    output=output_mask,
    unique=True,           # Each segment gets unique ID (for attribute queries)
    min_size=100,          # Remove segments smaller than 100 pixels
    max_size=None          # No upper size limit
)

# Convert raster mask → vector polygon file
sam.tiff_to_gpkg(output_mask, output_vector, simplify_tolerance=None)
# OR to shapefile:
sam.tiff_to_shp(output_mask, r"C:\GIS\outputs\segments.shp")
# OR to GeoJSON:
sam.tiff_to_geojson(output_mask, r"C:\GIS\outputs\segments.geojson")

print("✓ Segmentation complete")
```

### Point-prompt segmentation (click on what you want)
```python
sam = SamGeo(model_type="vit_h", automatic=False)
sam.set_image(image_path)

# Foreground points (1 = include this object)
# Coordinates in image pixel space [col, row] OR geographic coordinates
point_coords = [[500, 300], [510, 310]]   # Click on a building
point_labels = [1, 1]                      # 1=foreground, 0=background

sam.predict(
    point_coords=point_coords,
    point_labels=point_labels,
    point_crs="EPSG:4326",     # If using geographic coords
    output=r"C:\GIS\outputs\building_mask.tif"
)
```

### Box-prompt segmentation (draw a rectangle)
```python
sam.set_image(image_path)

# Bounding box [xmin, ymin, xmax, ymax] in image pixels or geographic CRS
bbox = [400, 200, 600, 400]

sam.predict(
    boxes=bbox,
    output=r"C:\GIS\outputs\field_mask.tif"
)
```

### Visualize results
```python
import leafmap
Map = leafmap.Map()
Map.add_raster(image_path, layer_name="Satellite Image")
Map.add_raster(output_mask, colormap="jet", layer_name="Segments", opacity=0.5)
Map
```

---

## Class 2: SamGeo2 (SAM v2 — Recommended)

```python
from samgeo import SamGeo2

sam2 = SamGeo2(
    model_id="sam2-hiera-large",    # tiny | small | base-plus | large
    device=None,                     # auto
    automatic=True,
    # Fine-tuning parameters (defaults work well for most imagery)
    points_per_side=32,              # Higher = more detail, slower
    pred_iou_thresh=0.8,             # Quality filter (0–1)
    stability_score_thresh=0.95,     # Stability filter (0–1)
    min_mask_region_area=100,        # Remove tiny segments
)
```

### Complete SAM2 workflow
```python
from samgeo import SamGeo2

# --- CHANGE THESE ---
IMAGE_PATH  = r"C:\GIS\data\sentinel2_composite.tif"
OUTPUT_DIR  = r"C:\GIS\outputs\samgeo2"
# --------------------

import os
os.makedirs(OUTPUT_DIR, exist_ok=True)

sam2 = SamGeo2(model_id="sam2-hiera-large", automatic=True)

# Run segmentation
mask_path = os.path.join(OUTPUT_DIR, "segments.tif")
vector_path = os.path.join(OUTPUT_DIR, "segments.gpkg")

sam2.generate(source=IMAGE_PATH, output=mask_path, unique=True)
sam2.raster_to_vector(mask_path, vector_path)

print(f"✓ Segments saved: {mask_path}")
print(f"✓ Vectors saved: {vector_path}")
```

### SAM2 with point/box prompts
```python
sam2 = SamGeo2(model_id="sam2-hiera-large", automatic=False)
sam2.set_image(IMAGE_PATH)

# Predict from a single point (geographic coordinates)
sam2.predict(
    point_coords=[[107.6, -6.9]],    # [lon, lat]
    point_labels=[1],                 # 1=foreground
    point_crs="EPSG:4326",
    output=os.path.join(OUTPUT_DIR, "object.tif")
)
```

---

## Class 3: LangSAM (Text-Prompted Segmentation)

Describe what to segment in plain text. Uses GroundingDINO for detection + SAM for precise masks.

```python
from samgeo.text_sam import LangSAM

# Initialize (downloads model on first run ~2GB)
lang_sam = LangSAM(model_type="vit_h")   # or SAM2: "sam2-hiera-large"

# Segment by text description
lang_sam.predict(
    image=IMAGE_PATH,
    text_prompt="building",             # What to find
    box_threshold=0.24,                 # Detection confidence (lower = finds more)
    text_threshold=0.24,
    output=r"C:\GIS\outputs\buildings.tif"
)

# Export detections to vector
lang_sam.raster_to_vector(
    r"C:\GIS\outputs\buildings.tif",
    r"C:\GIS\outputs\buildings.gpkg"
)
```

### Text prompt examples
```python
# Effective text prompts for satellite/aerial imagery:
"building"           # Building footprints
"road"               # Roads and highways
"tree"               # Individual trees
"water"              # Water bodies
"agricultural field" # Farm fields
"solar panel"        # Rooftop solar
"car"                # Vehicles (needs high-res imagery, <1m/px)
"ship"               # Ships in harbors
"swimming pool"      # Pools in suburbs
```

### Batch text segmentation
```python
import os
images = [f for f in os.listdir(r"C:\GIS\tiles") if f.endswith(".tif")]

for img_file in images:
    img_path = os.path.join(r"C:\GIS\tiles", img_file)
    out_path = os.path.join(r"C:\GIS\outputs", img_file.replace(".tif", "_buildings.tif"))
    lang_sam.predict(image=img_path, text_prompt="building",
                     box_threshold=0.24, text_threshold=0.24, output=out_path)
    print(f"✓ Processed: {img_file}")
```

---

## ArcGIS Pro Integration

### Method 1: ArcGIS Pro Toolbox (No-code)
samgeo ships an ArcGIS Pro toolbox. Install it:
1. In ArcGIS Pro → Insert → Toolbox → Add Toolbox
2. Browse to: `site-packages/samgeo/arcgis/samgeo_toolbox.atbx`
3. Run tools: "SAM Automatic Segmentation" or "SAM Text Segmentation"

### Method 2: ArcGIS Pro Notebook
```python
# Run inside ArcGIS Pro Notebook
from samgeo import SamGeo2
import arcpy
import os

# --- CHANGE THESE ---
IMAGE_PATH  = r"C:\GIS\data\imagery.tif"
OUTPUT_DIR  = r"C:\GIS\outputs"
# --------------------

sam2 = SamGeo2(model_id="sam2-hiera-large", automatic=True)
mask_path   = os.path.join(OUTPUT_DIR, "segments.tif")
vector_path = os.path.join(OUTPUT_DIR, "segments.shp")

sam2.generate(source=IMAGE_PATH, output=mask_path, unique=True)
sam2.raster_to_vector(mask_path, vector_path)

# Auto-add to active ArcGIS Pro map
aprx = arcpy.mp.ArcGISProject("CURRENT")
m = aprx.activeMap
m.addDataFromPath(vector_path)
print("✓ Segments added to ArcGIS Pro map")
```

### Method 3: Export from geemap → samgeo pipeline
```python
import ee, geemap
from samgeo import SamGeo2

# Step 1: Export area from GEE
ee.Initialize(project="your-project-id")
aoi = geemap.geocode("Surabaya, Indonesia").geometry()

s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
      .filterDate("2024-01-01", "2024-12-31")
      .filterBounds(aoi).filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
      .median().clip(aoi))

geemap.ee_export_image(s2, filename=r"C:\GIS\data\s2_surabaya.tif",
                        scale=10, region=aoi)

# Step 2: Segment the exported image
sam2 = SamGeo2(model_id="sam2-hiera-large", automatic=True)
sam2.generate(r"C:\GIS\data\s2_surabaya.tif",
              r"C:\GIS\outputs\surabaya_segments.tif", unique=True)
sam2.raster_to_vector(r"C:\GIS\outputs\surabaya_segments.tif",
                       r"C:\GIS\outputs\surabaya_segments.gpkg")
```

---

## Performance Guide

| Image Size | Model | Device | Time Estimate |
|-----------|-------|--------|--------------|
| 512×512px | SAM2 tiny | GPU (8GB) | ~5 sec |
| 1024×1024px | SAM2 large | GPU (8GB) | ~30 sec |
| 4096×4096px | SAM2 large | GPU (8GB) | ~5 min |
| 4096×4096px | SAM2 large | CPU | ~45 min |

**For large images (>4096px):**
```python
# Use tiling — process in chunks
sam2.generate(
    source=large_image_path,
    output=mask_path,
    batch=True,             # Enable tiled processing
    foreground=True         # Removes background noise between tiles
)
```

**GPU memory management:**
```python
sam2.clear_cuda_cache()    # Free VRAM between large jobs
```

---

## Error Recovery

| Error | Cause | Fix |
|-------|-------|-----|
| `CUDA out of memory` | Image too large for VRAM | Use `batch=True`, reduce `points_per_side`, or use CPU |
| `RuntimeError: No GPU` | No CUDA-capable GPU | Add `device="cpu"` — slower but works |
| `GroundingDINO not found` | Missing LangSAM dep | `pip install "segment-geospatial[text]"` |
| `tiff_to_gpkg` fails | Rasterio not installed | `pip install rasterio --break-system-packages` |
| Empty vector output | All segments filtered | Lower `min_size` or `pred_iou_thresh` |
| Checkpoint download fails | Network issue | Manually download from HuggingFace; set `checkpoint_dir` |
| ArcGIS toolbox not found | Wrong install path | Check `pip show segment-geospatial` for location |
