# ArcGIS Pro Integration Guide

Five integration patterns from simplest to most powerful, plus post-processing workflows.

---

## Pattern A — Export GeoTIFF → Import as Raster Layer
**Best for**: Detailed analysis, offline use, full styling control, publishable outputs.

### In Python (geemap)
```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# Your analysis result
result_image = ...  # any ee.Image

# Export to local GeoTIFF
geemap.ee_export_image(
    result_image.toFloat(),       # toFloat() ensures proper floating-point storage
    filename=r'C:\Users\YourName\Documents\ArcGIS\Projects\MyProject\result.tif',
    scale=10,                      # Resolution in meters
    crs='EPSG:4326',               # WGS84 — ArcGIS Pro will reproject on-the-fly
    region=aoi,
    file_per_band=False            # True = one .tif per band
)
print("Export complete!")
```

### In ArcGIS Pro
1. Open ArcGIS Pro → open or create a Map
2. **Method 1 (easiest)**: Open Windows Explorer, navigate to the .tif, drag it onto the map canvas
3. **Method 2**: Catalog pane → Folders → navigate to file → right-click → Add to Current Map
4. **Method 3**: Insert tab → Add Data → Browse to file → OK

### Styling in ArcGIS Pro
- Right-click layer → Symbology
- **For NDVI/continuous**: Renderer = Stretch → Color Scheme = red-to-green ramp
- **For classified**: Renderer = Unique Values → assign colors per class
- **For RGB composite**: Renderer = RGB Composite → assign R, G, B bands
- **Transparency**: Contents panel → drag Opacity/Transparency slider

---

## Pattern B — Multi-Band Stack Export
**Best for**: Exporting multiple indices in one file for efficient ArcGIS Pro work.

```python
# Stack multiple bands into one GeoTIFF
ndvi = composite.normalizedDifference(['B8', 'B4']).rename('NDVI')
ndwi = composite.normalizedDifference(['B3', 'B8']).rename('NDWI')
ndbi = composite.normalizedDifference(['B11', 'B8']).rename('NDBI')
dem  = ee.ImageCollection('COPERNICUS/DEM/GLO30').mosaic().select('DEM')

stacked = ndvi.addBands(ndwi).addBands(ndbi).addBands(dem)

geemap.ee_export_image(
    stacked.toFloat(),
    filename='multi_band_stack.tif',
    scale=10,
    region=aoi,
    file_per_band=False   # All bands in one file
)
# In ArcGIS Pro: each band shows separately in Symbology → choose which to display
```

---

## Pattern C — GEE Tile URL as Web Tile Layer
**Best for**: Quick visualization of large areas, no download, instant preview in ArcGIS Pro.
**Limitation**: Tiles are temporary (expire after ~48 hours), requires internet, not for production.

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

ndvi = ...  # your image
vis  = {'min': 0, 'max': 0.8, 'palette': ['#d73027', '#fee090', '#1a9850']}

# Get the tile URL
map_id = ndvi.getMapId(vis)
tile_url = map_id['tile_fetcher'].url_format
print("Copy this URL into ArcGIS Pro:")
print(tile_url)
```

### Adding tile URL to ArcGIS Pro
1. Insert tab → Connections → New WMTS Server — paste URL (if WMTS format)
2. Or: Insert → Add Data → From Path → paste the tile URL (works for XYZ tiles in Pro 2.6+)
3. Or use the "Map Service" option if the URL ends in `/MapServer`

---

## Pattern D — Export Vector Features (Shapefile / GeoJSON)
**Best for**: Classified zones, administrative boundaries, flood polygons, point data.

```python
# Export classified polygons as shapefile
classified = ndvi.gt(0.3)  # Example: areas where NDVI > 0.3

# Raster to vector
vectors = classified.reduceToVectors(
    geometry=aoi,
    scale=30,
    geometryType='polygon',
    eightConnected=True,
    labelProperty='vegetation',
    maxPixels=1e13,
    bestEffort=True
)

# Filter out small polygons (noise reduction)
vectors_clean = vectors.filter(ee.Filter.gt('count', 100))  # min 100 pixels

geemap.ee_to_shp(vectors_clean, filename='vegetation_zones.shp')
# In ArcGIS Pro: drag the .shp into the map, or use Add Data
```

### Export time-series statistics as CSV
```python
# Per-zone zonal statistics
zonal = ndvi.reduceRegions(
    collection=admin_boundaries,  # ee.FeatureCollection of zones
    reducer=ee.Reducer.mean().combine(ee.Reducer.stdDev(), '', True),
    scale=10
)
geemap.ee_to_csv(zonal, filename='zonal_stats.csv')
# In ArcGIS Pro: Insert → Add XY Data, or join to attribute table
```

---

## Pattern E — Full arcpy Integration (Advanced)
**Best for**: Automated pipelines, batch processing, ArcGIS Pro notebooks, production workflows.

See `scripts/arcgis_bridge.py` for complete helper functions.

```python
# Run inside ArcGIS Pro's Python Notebook
import arcpy
import ee
import geemap
from pathlib import Path

ee.Initialize(project='YOUR-PROJECT-ID')

# Use current ArcGIS Pro map extent as AOI
extent = arcpy.env.extent
aoi = ee.Geometry.Rectangle([extent.XMin, extent.YMin, extent.XMax, extent.YMax])

# Run GEE analysis
composite = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterDate('2023-01-01', '2023-12-31') \
    .filterBounds(aoi) \
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
    .map(lambda img: img.divide(10000)) \
    .median()
ndvi = composite.normalizedDifference(['B8', 'B4'])

# Export to project folder
aprx = arcpy.mp.ArcGISProject("CURRENT")
project_folder = Path(aprx.filePath).parent
output_path = str(project_folder / 'ndvi_gee.tif')

geemap.ee_export_image(ndvi.toFloat(), filename=output_path, scale=10, region=aoi)

# Immediately add to current ArcGIS Pro map
active_map = aprx.activeMap
active_map.addDataFromPath(output_path)
print(f"✅ NDVI layer added: {output_path}")
```

---

## Post-Processing in ArcGIS Pro

### Reclassify NDVI into land cover zones
```
Geoprocessing → Reclassify (Spatial Analyst)
Input raster: ndvi.tif
Reclass field: Value
Remap table:
  -1.0 to 0.0 → 1 (Water/Bare)
   0.0 to 0.2 → 2 (Sparse)
   0.2 to 0.4 → 3 (Moderate)
   0.4 to 0.6 → 4 (Healthy)
   0.6 to 1.0 → 5 (Dense)
```

### Reduce noise with Majority Filter
```
Geoprocessing → Majority Filter (Spatial Analyst → Generalization)
Input: classified.tif
Number of neighbors: 8
Majority definition: Majority
→ Removes isolated pixels (salt-and-pepper noise)
```

### Calculate area per class
```
Geoprocessing → Tabulate Area (Spatial Analyst → Zonal)
Input zone raster: administrative_boundaries
Input class raster: classified.tif
Output table: area_stats.dbf
→ Produces area (m²) per class per administrative zone
```

### Zonal Statistics as Table
```
Geoprocessing → Zonal Statistics as Table
Input zone raster or feature: watersheds.shp
Input value raster: ndvi.tif
Statistics type: All (Mean, Std, Min, Max, Median)
→ Output table joins directly to attribute table
```

### Create Map Layout for Export
```
Insert → New Layout → choose paper size
Add Map Frame (drag from Insert menu onto layout)
Insert → Legend → select which layers
Insert → North Arrow
Insert → Scale Bar
Insert → Text for title
Share → Export Layout → PDF/PNG (300 dpi for publication)
```

---

## Publishing to ArcGIS Online (from GEE results)

```python
# Step 1: Export to Google Drive
task = ee.batch.Export.image.toDrive(
    image=result.toFloat(),
    description='publish_to_agol',
    folder='GEE_Exports',
    scale=30, region=aoi, maxPixels=1e13,
    fileFormat='GeoTIFF',
    formatOptions={'cloudOptimized': True}  # COG for streaming
)
task.start()
# Wait for task to complete, download from Google Drive

# Step 2: In ArcGIS Online
# Content → Add Item → From Computer → upload the .tif
# Publish as: Tile Layer (for visualization) or Image Layer (for analysis)

# Step 3: Use in field with ArcGIS Field Maps or Survey123
```

---

## Coordinate Reference System (CRS) Guide

| Situation | CRS to Use |
|-----------|-----------|
| Global / WGS84 (default) | EPSG:4326 |
| Web mapping (ArcGIS Online, slippy maps) | EPSG:3857 |
| Sub-Saharan Africa (accurate distances) | EPSG:32632–32638 (UTM zones) |
| East Africa | EPSG:32636 (UTM 36N) or 32737 (36S) |
| South/Southeast Asia | EPSG:32644–32648 |
| Middle East | EPSG:32637–32640 |
| Europe | EPSG:3035 (LAEA) or local national grids |
| Americas | EPSG:32614–32620 |
| Australia | EPSG:28350–28356 (GDA94 MGA) |

```python
# Export with specific CRS
geemap.ee_export_image(
    result.reproject(crs='EPSG:32636', scale=10),
    filename='result_utm36n.tif',
    scale=10,
    region=aoi,
    crs='EPSG:32636'
)
```

---

## Troubleshooting ArcGIS Pro Integration

| Problem | Solution |
|---------|---------|
| GeoTIFF appears black | Symbology → Stretch → Estimate Statistics |
| CRS warning | Allow ArcGIS to reproject on-the-fly (fine for display) |
| Export too large | Increase scale value; use Google Drive export for >500km² |
| No data pixels visible | Check NoData value in raster properties; set transparent |
| File locked (can't overwrite) | Remove layer from map before re-exporting with same filename |
| Raster misaligned | Check CRS — re-export with explicit `crs=` matching your project |
| Values seem wrong | Check if scale factor was applied (Landsat: ×0.0000275+(-0.2)) |
