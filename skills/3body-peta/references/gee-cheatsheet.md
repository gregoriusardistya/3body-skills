# GEE cheatsheet (moved verbatim from SKILL.md lines 203-562)
## Workflow Decision Engine

### Step 1 — Identify what is being asked

**Phenomenon categories** (determines dataset choice):
- Vegetation / agriculture → Sentinel-2, Landsat, MODIS NDVI
- Water / floods / wetlands → Sentinel-1 SAR, JRC Surface Water, Sentinel-2 MNDWI
- Urban / built-up → Landsat NDBI, Dynamic World, GHSL, Nighttime Lights
- Forest / deforestation → Hansen GFC, PRODES, Dynamic World
- Climate / rainfall / drought → CHIRPS, ERA5, TerraClimate, MODIS LST
- Fire / burn scars → VIIRS, MODIS Fire, NBR from Landsat/Sentinel
- DEM / terrain / slope → Copernicus DEM, SRTM, ALOS AW3D
- Land cover classification → Dynamic World, ESA WorldCover, MODIS MCD12
- Air quality → Sentinel-5P TROPOMI (NO2, CO, SO2, O3, CH4, aerosol)
- SAR / radar specific → Sentinel-1 GRD (VV, VH polarizations)
- Population / demographics → WorldPop, GHSL, GPW
- Ocean / coastal → Sentinel-2, MODIS Aqua, Copernicus Marine

**Scale categories** (determines performance strategy):
- Single city / district → direct export, scale=10–30m
- Country-level → scale=100–500m, tiled export, or Google Drive
- Continental / global → scale=500m–1km, Cloud Optimized GeoTIFF, batch task

**Temporal categories**:
- Single snapshot → `.median()` or `.mosaic()` composite
- Seasonal / annual → date-filtered median composite per period
- Multi-year trend → per-year composites → chart or animation
- Near-real-time → latest available image, no composite
- Time series statistics → `.map()` over date sequence → featureCollection → chart/CSV

### Step 2 — Select and justify the dataset

Always explain the dataset choice:
- What it measures and how (active sensor vs passive, optical vs radar)
- Spatial resolution tradeoff (fine detail vs wide coverage)
- Temporal coverage (how far back, how often updated)
- Any known limitations (cloud cover, striping, saturation)

### Step 3 — Choose the processing approach

Match the approach to the task:

| Need | Approach |
|------|---------|
| Quick visualization | `.median()` composite + `Map.addLayer()` |
| Accurate measurement | `.reduceRegion()` statistics |
| Change detection | Two composites → subtract or threshold difference |
| Classification | Supervised (Random Forest) or unsupervised (k-means) |
| Time series | `.map()` over date list → chart |
| Large area export | `ee.batch.Export` to Drive → download |
| ArcGIS integration | `geemap.ee_export_image()` → GeoTIFF → import |

### Step 4 — Determine output format

| User destination | Output format | Method |
|-----------------|--------------|--------|
| Jupyter Notebook | Interactive map | `Map.addLayer()` + `Map` |
| ArcGIS Pro | GeoTIFF | `geemap.ee_export_image()` |
| ArcGIS Online | Web tile / REST | GEE tile URL or Export to Drive → ArcGIS Online |
| Report / publication | Static PNG/PDF | `Map.to_image()` or `geemap.cartoee` |
| Data table | CSV / DataFrame | `geemap.ee_to_df()` or `.reduceRegion()` |
| Vector / shapefile | .shp / GeoJSON | `geemap.ee_to_shp()` |

---

## GEE Object Types — Know These

Understanding GEE object types prevents the most common errors:

```
ee.Image           — Single raster (bands, scale, projection)
ee.ImageCollection — Stack of images (filter → process → composite)
ee.Geometry        — Point, LineString, Polygon, Rectangle, MultiPolygon
ee.Feature         — Geometry + properties (attributes)
ee.FeatureCollection — Table of Features (like a shapefile)
ee.Number          — Single scalar value (server-side computation)
ee.List            — Ordered collection (server-side)
ee.Dictionary      — Key-value pairs (server-side)
ee.Date            — Date object
ee.Reducer         — Aggregation function (mean, sum, max, histogram...)
```

**Critical rule**: GEE objects are lazy — computation happens on Google's servers, not locally.
Call `.getInfo()` only when you need a Python value. Never call `.getInfo()` inside a `.map()` loop.

**Server-side vs client-side pattern:**
```python
# CORRECT — server-side computation stays on GEE
mean_ndvi = ndvi.reduceRegion(ee.Reducer.mean(), aoi, 30)

# CORRECT — pull to Python only for final output
value = mean_ndvi.get('NDVI').getInfo()
print(f"Mean NDVI: {value:.3f}")

# WRONG — never do this (crashes on large data)
for pixel in ndvi.getInfo()['features']:  # DO NOT DO THIS
    pass
```

---

## Cloud Masking — Required for Optical Sensors

Always apply cloud masking before computing indices on Landsat or Sentinel-2. Reference `scripts/gee_toolkit.py` for ready-to-use masking functions.

### Sentinel-2 cloud masking (QA60 band)
```python
def mask_s2_clouds(image):
    qa = image.select('QA60')
    cloud_bit_mask = 1 << 10
    cirrus_bit_mask = 1 << 11
    mask = qa.bitwiseAnd(cloud_bit_mask).eq(0).And(
           qa.bitwiseAnd(cirrus_bit_mask).eq(0))
    return image.updateMask(mask).divide(10000)  # Scale to 0–1 reflectance

s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterDate(START, END).filterBounds(aoi) \
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
    .map(mask_s2_clouds)
```

### Landsat 8/9 cloud masking (QA_PIXEL band)
```python
def mask_landsat_clouds(image):
    qa = image.select('QA_PIXEL')
    cloud_mask = qa.bitwiseAnd(1 << 3).eq(0)      # Cloud
    shadow_mask = qa.bitwiseAnd(1 << 4).eq(0)     # Cloud shadow
    mask = cloud_mask.And(shadow_mask)
    # Scale optical bands
    optical = image.select('SR_B.').multiply(0.0000275).add(-0.2)
    thermal = image.select('ST_B.*').multiply(0.00341802).add(149.0)
    return image.addBands(optical, None, True).addBands(thermal, None, True).updateMask(mask)

ls = ee.ImageCollection('LANDSAT/LC09/C02/T1_L2') \
    .filterDate(START, END).filterBounds(aoi) \
    .map(mask_landsat_clouds)
```

### MODIS (no cloud masking needed for most products)
MODIS products like MOD13Q1 (NDVI) already have QA filtering applied.
For raw MODIS, use the `state_1km` or `SummaryQA` band to mask:
```python
def mask_modis(image):
    qa = image.select('SummaryQA')
    return image.updateMask(qa.lte(1))  # 0=good, 1=marginal OK, 2+=bad
```

---

## Spectral Index Reference (Complete)

### Band assignments by sensor

| Index | Sentinel-2 | Landsat 8/9 (scaled) | MODIS MOD09GA |
|-------|-----------|---------------------|--------------|
| NDVI | (B8-B4)/(B8+B4) | (SR_B5-SR_B4)/(SR_B5+SR_B4) | (sur_refl_b02-sur_refl_b01) |
| NDWI (McFeeters) | (B3-B8)/(B3+B8) | (SR_B3-SR_B5)/(SR_B3+SR_B5) | — |
| MNDWI (Xu) | (B3-B11)/(B3+B11) | (SR_B3-SR_B6)/(SR_B3+SR_B6) | — |
| NDBI | (B11-B8)/(B11+B8) | (SR_B6-SR_B5)/(SR_B6+SR_B5) | — |
| EVI | expression | expression | — |
| SAVI | expression | expression | — |
| NBR | (B8-B12)/(B8+B12) | (SR_B5-SR_B7)/(SR_B5+SR_B7) | — |
| BSI | expression | expression | — |
| NDRE | (B8A-B5)/(B8A+B5) | — (no Red Edge) | — |

### ee.Image.expression() syntax for complex indices
```python
# EVI — always use expression() for 3+ band formulas
evi = image.expression(
    '2.5 * ((NIR - RED) / (NIR + 6 * RED - 7.5 * BLUE + 1))',
    {'NIR': image.select('B8'), 'RED': image.select('B4'), 'BLUE': image.select('B2')}
).rename('EVI')

# SAVI (L=0.5 for moderate vegetation)
savi = image.expression(
    '((NIR - RED) / (NIR + RED + L)) * (1 + L)',
    {'NIR': image.select('B8'), 'RED': image.select('B4'), 'L': 0.5}
).rename('SAVI')

# BSI (Bare Soil Index)
bsi = image.expression(
    '((SWIR1 + RED) - (NIR + BLUE)) / ((SWIR1 + RED) + (NIR + BLUE))',
    {'SWIR1': image.select('B11'), 'RED': image.select('B4'),
     'NIR': image.select('B8'), 'BLUE': image.select('B2')}
).rename('BSI')

# Red Edge NDVI (Sentinel-2 only — more sensitive than standard NDVI)
ndre = image.normalizedDifference(['B8A', 'B5']).rename('NDRE')
```

---

## reduceRegion — Spatial Statistics

Use this whenever the user needs numbers, not just visuals:

```python
# Single statistic
stats = image.reduceRegion(
    reducer=ee.Reducer.mean(),
    geometry=aoi,
    scale=30,           # Match your image's native resolution
    maxPixels=1e13,     # Increase for large areas
    bestEffort=True     # Automatically adjusts scale if maxPixels exceeded
)
value = stats.get('band_name').getInfo()

# Multiple statistics at once
stats = image.reduceRegion(
    reducer=ee.Reducer.mean()
                    .combine(ee.Reducer.stdDev(), '', True)
                    .combine(ee.Reducer.minMax(), '', True)
                    .combine(ee.Reducer.percentile([25, 75]), '', True),
    geometry=aoi, scale=30, maxPixels=1e13
)

# Per-zone statistics (like zonal statistics in ArcGIS)
zonal_stats = image.reduceRegions(
    collection=zones_feature_collection,
    reducer=ee.Reducer.mean(),
    scale=30
)
geemap.ee_to_csv(zonal_stats, filename='zonal_stats.csv')
```

---

## Time Series Analysis

### Monthly/Annual composite time series
```python
import ee
import pandas as pd
import matplotlib.pyplot as plt

years = ee.List.sequence(START_YEAR, END_YEAR)

def annual_ndvi(year):
    y = ee.Number(year).int()
    img = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
        .filterDate(ee.Date.fromYMD(y, 6, 1), ee.Date.fromYMD(y, 8, 31)) \
        .filterBounds(aoi) \
        .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
        .map(mask_s2_clouds) \
        .median() \
        .normalizedDifference(['B8', 'B4'])
    mean = img.reduceRegion(ee.Reducer.mean(), aoi, 10).get('nd')
    return ee.Feature(None, {'year': year, 'mean_ndvi': mean})

ts = ee.FeatureCollection(years.map(annual_ndvi))
df = geemap.ee_to_df(ts)
df.plot(x='year', y='mean_ndvi', marker='o', title='Annual NDVI Trend')
plt.savefig('ndvi_trend.png', dpi=150)
```

### Interactive time series chart in geemap
```python
# Built-in geemap chart (Jupyter only)
geemap.create_timeseries_chart(
    source=ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
        .filterDate('2020-01-01', '2024-12-31').filterBounds(aoi)
        .map(lambda img: img.normalizedDifference(['B8','B4']).rename('NDVI').copyProperties(img, ['system:time_start'])),
    region=aoi,
    band='NDVI',
    scale=10,
    x_label='Date',
    y_label='NDVI',
    title='Vegetation Time Series'
)
```

---

## Batch Export to Google Drive (Large Areas)

For areas too large for `ee_export_image()`, always use the batch task:

```python
task = ee.batch.Export.image.toDrive(
    image=result.toFloat(),        # Ensure float32 for rasters
    description='my_analysis',     # Shows in GEE Tasks tab
    folder='GEE_Exports',          # Google Drive folder name (auto-created)
    fileNamePrefix='result_2023',
    scale=30,
    crs='EPSG:4326',
    region=aoi,
    maxPixels=1e13,
    fileFormat='GeoTIFF'
)
task.start()

# Monitor status
import time
while task.active():
    status = task.status()
    print(f"State: {status['state']} — {status.get('description', '')}")
    time.sleep(30)
print("Export complete! Check Google Drive.")
```

---

## Error Recovery Guide

When users encounter errors, follow this decision tree:

| Error message | Root cause | Fix |
|--------------|-----------|-----|
| `EEException: Not signed up` | GEE account pending | Re-apply at earthengine.google.com, check email |
| `Project not found` | Wrong project ID | Copy exact ID from console.cloud.google.com |
| `Computation timed out` | Area too large or scale too fine | Increase `scale=`, use `bestEffort=True`, or batch export |
| `User memory limit exceeded` | Too much data loaded | Use `.filterBounds()` and `.filterDate()` earlier |
| `Band ... not found` | Wrong band name for sensor | Check band names in `references/datasets-catalog.md` |
| `Cannot export pixel count > ...` | maxPixels limit | Add `maxPixels=1e13` to reduceRegion/export |
| `No valid pixels` | Cloud cover too high | Relax cloud filter or widen date range |
| `Module not found: geemap` | Wrong conda env active | Run `conda activate geemap_env` |
| `ImportError: earthengine-api` | ee not installed | `pip install earthengine-api` |
| Black GeoTIFF in ArcGIS | Min/max stats not computed | Symbology → Stretch → Estimate Statistics |

---

## ArcGIS Pro Quick Integration (Summary)

Full details in `references/arcgis-integration.md`.

**Fastest path — tile URL in ArcGIS Pro:**
```python
map_id = result.getMapId({'min': 0, 'max': 1, 'palette': ['red','yellow','green']})
print("Tile URL:", map_id['tile_fetcher'].url_format)
# In ArcGIS Pro: Insert → Connections → New XYZ Tile Server → paste URL
```

**Best quality — exported GeoTIFF:**
```python
geemap.ee_export_image(result, filename='output.tif', scale=30, region=aoi,
                       crs='EPSG:4326', file_per_band=False)
# ArcGIS Pro: drag .tif into Contents panel, or Insert → Add Data
```

**Full arcpy pipeline (advanced):** see `scripts/arcgis_bridge.py`

---

## Common Environmental Indices (Quick Reference)

| Index | Sentinel-2 | Value Range | Interpretation |
|-------|-----------|-------------|----------------|
| NDVI | (B8-B4)/(B8+B4) | -1 to +1 | <0.2 bare, 0.2-0.4 sparse, 0.4-0.8 healthy |
| NDWI | (B3-B8)/(B3+B8) | -1 to +1 | >0 = open water |
| MNDWI | (B3-B11)/(B3+B11) | -1 to +1 | >0 = water (better in urban) |
| NDBI | (B11-B8)/(B11+B8) | -1 to +1 | >0 = built-up area |
| EVI | 2.5×(B8-B4)/(B8+6×B4-7.5×B2+1) | 0 to ~1 | More sensitive than NDVI in dense veg |
| SAVI | (B8-B4)/(B8+B4+0.5)×1.5 | -1 to +1 | Better NDVI for arid/sparse veg |
| NBR | (B8-B12)/(B8+B12) | -1 to +1 | >0.1 = vegetated, <-0.1 = burned |
| BSI | (B11+B4-B8-B2)/(B11+B4+B8+B2) | -1 to +1 | >0 = bare soil |
| NDRE | (B8A-B5)/(B8A+B5) | -1 to +1 | Crop stress, chlorophyll content |
| LSWI | (B8-B11)/(B8+B11) | -1 to +1 | Leaf/canopy water content |

---

