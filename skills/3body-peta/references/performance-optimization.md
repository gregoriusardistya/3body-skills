# Performance Optimization — Scale, Speed, and Large-Area Processing

Understanding GEE's execution model is essential: all computations run on Google's servers (not your machine), results stream to you. The bottlenecks are: (1) too much data requested, (2) scale too fine for the area, (3) inefficient filtering, (4) export size limits.

---

## The Scale Rule — Most Important Optimization

Scale (resolution in meters) has a cubic effect on computation: halving the scale = 8x more pixels to process. Always match scale to the dataset's native resolution and the analysis goal.

| Area Size | Recommended Scale | Dataset Match |
|-----------|------------------|---------------|
| Single field (< 1 km²) | 10m | Sentinel-2 native |
| District / city | 10–30m | Sentinel-2 or Landsat |
| Province / state | 30–100m | Landsat or MODIS |
| Country | 100–500m | MODIS or low-res Landsat |
| Continent / global | 500m–1km | MODIS, ERA5 |

**Never** use `scale=10` for a country-level analysis. Use `scale=250` or higher.

```python
# Auto-adjust scale with bestEffort=True — GEE will find the right scale automatically
stats = image.reduceRegion(
    reducer=ee.Reducer.mean(),
    geometry=aoi,
    scale=30,
    maxPixels=1e13,
    bestEffort=True   # If maxPixels exceeded, coarsens scale automatically
)
```

---

## Filter First, Always

The golden rule: filter the ImageCollection as early as possible, before any processing.

```python
# WRONG — processes everything, then filters
result = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .map(compute_ndvi) \
    .filterDate(START, END) \
    .filterBounds(aoi)

# CORRECT — filters down to the small subset first, then processes
result = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterDate(START, END) \       # ← filter time first
    .filterBounds(aoi) \            # ← filter space second
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \  # ← filter quality third
    .map(compute_ndvi)              # ← then process the remaining images
```

This can reduce computation by 100–1000x for global collections.

---

## Local Export vs. Google Drive Export

| Method | When to Use | Max Size | Speed |
|--------|------------|---------|-------|
| `geemap.ee_export_image()` | City or district level | ~1 GB | Fast (synchronous) |
| `ee.batch.Export.image.toDrive()` | Country to global | Unlimited (tiled) | Async (task queue) |

### Local export (for areas up to ~500km²)
```python
geemap.ee_export_image(
    image.toFloat(),
    filename='output.tif',
    scale=30,
    region=aoi,
    crs='EPSG:4326',
    file_per_band=False
)
```

### Google Drive export (for large areas — best practice)
```python
task = ee.batch.Export.image.toDrive(
    image=image.toFloat(),
    description='analysis_name',
    folder='GEE_Exports',
    fileNamePrefix='result',
    scale=30,
    crs='EPSG:4326',
    region=aoi,
    maxPixels=1e13,
    fileFormat='GeoTIFF',
    fileDimensions=None  # or [4096, 4096] to force specific tile size
)
task.start()
print("Task submitted. Monitor: https://code.earthengine.google.com/tasks")

# Poll for completion
import time
while task.active():
    print(f"Status: {task.status()['state']}")
    time.sleep(30)
print("Done!")
```

### Tiled export for very large areas
```python
def export_tiled(image, aoi, tile_size_deg: float = 5.0, scale: int = 30,
                 base_name: str = 'tile', folder: str = 'GEE_Exports'):
    """
    Split a large AOI into tiles and export each as a separate GeoTIFF.
    Recommended for areas larger than a country.
    """
    bounds = aoi.bounds().getInfo()['coordinates'][0]
    west, south = bounds[0]
    east, north = bounds[2]

    tasks = []
    tile_num = 0
    lon = west
    while lon < east:
        lat = south
        while lat < north:
            tile = ee.Geometry.Rectangle([lon, lat,
                                           min(lon+tile_size_deg, east),
                                           min(lat+tile_size_deg, north)])
            tile_img = image.clip(tile)
            task = ee.batch.Export.image.toDrive(
                image=tile_img.toFloat(),
                description=f'{base_name}_{tile_num:03d}',
                folder=folder,
                fileNamePrefix=f'{base_name}_{tile_num:03d}',
                scale=scale, region=tile, maxPixels=1e13
            )
            task.start()
            tasks.append(task)
            tile_num += 1
            lat += tile_size_deg
        lon += tile_size_deg

    print(f"Submitted {tile_num} export tiles")
    return tasks
```

---

## Memory and Computation Limits

### GEE free tier limits
- Interactive computation: ~5 minutes per request
- Export: 10 million km² per export task
- Concurrent tasks: 3000 EECU-seconds (auto-throttled)
- Asset storage: 250 GB

### Hitting "Computation timed out" or "Too many pixels"
```python
# Fix 1: Reduce maxPixels limit isn't the issue — increase it
stats = image.reduceRegion(reducer, aoi, scale=30, maxPixels=1e13)

# Fix 2: Use bestEffort — GEE auto-coarsens scale until it fits
stats = image.reduceRegion(reducer, aoi, scale=30, maxPixels=1e9, bestEffort=True)

# Fix 3: Clip to AOI before any computation
image_clipped = image.clip(aoi)

# Fix 4: Process fewer bands — select only what you need
image_ndvi_only = image.select(['B8', 'B4']).normalizedDifference(['B8', 'B4'])
```

### "User memory limit exceeded"
This means too much data is being loaded into GEE's memory. Fix:
```python
# Apply spatial filter BEFORE temporal filter
collection = ee.ImageCollection('DATASET') \
    .filterBounds(aoi) \        # spatial first — biggest reduction
    .filterDate(START, END)     # temporal second
```

---

## Efficient Composite Building

### DO NOT use .toList() to iterate collections
```python
# WRONG — materializes the entire collection, very slow
images = collection.toList(100)
for i in range(100):
    img = ee.Image(images.get(i))  # 100 server calls
```

### DO use .map() for server-side iteration
```python
# CORRECT — stays server-side, runs in parallel
def process(image):
    return image.normalizedDifference(['B8', 'B4']).rename('NDVI')

ndvi_collection = collection.map(process)  # one server call
composite = ndvi_collection.median()        # one server call
```

### Combining Landsat 8 and 9 for longer time series
```python
def harmonize_bands(image):
    """Rename Landsat 8/9 bands to a common scheme."""
    return image.rename(['blue','green','red','nir','swir1','swir2','thermal','QA'])

ls8 = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2') \
    .filterDate(START, END).filterBounds(aoi) \
    .map(mask_landsat89_clouds) \
    .select(['SR_B2','SR_B3','SR_B4','SR_B5','SR_B6','SR_B7','ST_B10','QA_PIXEL']) \
    .map(harmonize_bands)

ls9 = ee.ImageCollection('LANDSAT/LC09/C02/T1_L2') \
    .filterDate(START, END).filterBounds(aoi) \
    .map(mask_landsat89_clouds) \
    .select(['SR_B2','SR_B3','SR_B4','SR_B5','SR_B6','SR_B7','ST_B10','QA_PIXEL']) \
    .map(harmonize_bands)

combined = ls8.merge(ls9).sort('system:time_start')
```

---

## Cloud Optimized GeoTIFF (COG) for Large Datasets

COG format allows ArcGIS Pro and QGIS to stream just the visible portion of a large raster without downloading the whole file. ArcGIS Pro 3.0+ supports COG natively.

```python
# Export as COG (just specify format)
task = ee.batch.Export.image.toDrive(
    image=image.toFloat(),
    description='cog_export',
    folder='GEE_Exports',
    scale=30, region=aoi, maxPixels=1e13,
    fileFormat='GeoTIFF',
    formatOptions={'cloudOptimized': True}  # ← COG flag
)
task.start()
```

In ArcGIS Pro: Insert → Add Data → From Path → paste the Google Drive share link (requires Drive file sharing enabled).

---

## Caching and Re-use

If you're doing multiple analyses on the same composite, compute it once and reuse:
```python
# Compute composite once
composite = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterDate(START, END).filterBounds(aoi) \
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
    .map(mask_s2_clouds).median()

# Derive multiple indices from the same composite (efficient)
ndvi  = composite.normalizedDifference(['B8', 'B4']).rename('NDVI')
ndwi  = composite.normalizedDifference(['B3', 'B8']).rename('NDWI')
ndbi  = composite.normalizedDifference(['B11', 'B8']).rename('NDBI')

# Stack all indices into one image for a single export
stacked = ndvi.addBands(ndwi).addBands(ndbi)
geemap.ee_export_image(stacked, filename='indices_stack.tif', scale=10, region=aoi)
```

---

## Performance Cheat Sheet

| Problem | Fix |
|---------|-----|
| Slow computation | filterBounds + filterDate first; increase scale |
| Export too large | Use Google Drive export; increase scale; tile the area |
| "Computation timed out" | Increase scale; add bestEffort=True |
| "Too many pixels" | maxPixels=1e13; bestEffort=True |
| "User memory limit" | filterBounds before filterDate; clip to AOI |
| Map loads slowly | Reduce number of visible layers; use lower scale for preview |
| Repeated same composite | Compute once, derive all products from it |
