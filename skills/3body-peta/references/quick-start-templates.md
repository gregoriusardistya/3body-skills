# Quick-Start Templates
# Zero-to-Map Copy-Paste Starters for geemap + GEE

## How to Use This File
1. Find the template that matches your goal
2. Copy the entire block into a Jupyter cell
3. Change the values in the **"CHANGE THESE"** section
4. Run cell by cell — each block is self-contained

---

## Template 0 — Environment Check (Run This First, Every Session)

```python
# ============================================================
# TEMPLATE 0: ENVIRONMENT CHECK
# Run this FIRST every session to confirm everything is working
# ============================================================
import ee
import geemap

# --- CHANGE THESE ---
GEE_PROJECT = "your-gee-project-id"   # Your Google Cloud project ID
# --------------------

ee.Initialize(project=GEE_PROJECT)
Map = geemap.Map()

# Confirm working
test = ee.Number(42).getInfo()
print(f"✓ geemap {geemap.__version__} ready")
print(f"✓ GEE connection OK (test value: {test})")
print(f"✓ Project: {GEE_PROJECT}")
```

---

## Template 1 — NDVI Vegetation Map (Sentinel-2)

**What it makes**: Green-to-brown vegetation map for any city or region, cloud-free.

```python
# ============================================================
# TEMPLATE 1: NDVI VEGETATION MAP
# Sensor: Sentinel-2 | Resolution: 10m | Cloud-free composite
# ============================================================
import ee
import geemap

# --- CHANGE THESE ---
GEE_PROJECT  = "your-gee-project-id"
LOCATION     = "Jakarta, Indonesia"    # City/country name OR use bbox below
START_DATE   = "2024-01-01"
END_DATE     = "2024-12-31"
OUTPUT_FILE  = r"C:\GIS\outputs\ndvi_jakarta_2024.tif"
# --------------------

ee.Initialize(project=GEE_PROJECT)
Map = geemap.Map()

# Area of interest
aoi = geemap.geocode(LOCATION).geometry()

# Cloud-free Sentinel-2 composite
def mask_s2(image):
    qa = image.select("QA60")
    cloud_mask = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
    return image.updateMask(cloud_mask).divide(10000)

s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
      .filterDate(START_DATE, END_DATE)
      .filterBounds(aoi)
      .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
      .map(mask_s2)
      .median()
      .clip(aoi))

# NDVI calculation
ndvi = s2.normalizedDifference(["B8", "B4"]).rename("NDVI")

# Visualization
vis = {"min": -0.2, "max": 0.8, "palette": ["brown", "yellow", "lightgreen", "darkgreen"]}
Map.centerObject(aoi, 10)
Map.addLayer(ndvi, vis, "NDVI 2024")
Map.add_colorbar(palette=vis["palette"], vmin=vis["min"], vmax=vis["max"],
                 label="NDVI (vegetation health)")

# Export to GeoTIFF for ArcGIS Pro
geemap.ee_export_image(ndvi, filename=OUTPUT_FILE, scale=10, region=aoi,
                       file_per_band=False)
print(f"✓ Exporting to: {OUTPUT_FILE}")
Map
```

---

## Template 2 — Flood Detection (SAR, Works in Cloudy Conditions)

**What it makes**: Flood extent map using Sentinel-1 radar — works through clouds and smoke.

```python
# ============================================================
# TEMPLATE 2: FLOOD DETECTION — SAR (Sentinel-1)
# Works through clouds | No optical imagery needed
# ============================================================
import ee
import geemap

# --- CHANGE THESE ---
GEE_PROJECT   = "your-gee-project-id"
LOCATION      = "Demak, Central Java, Indonesia"
BEFORE_START  = "2024-01-01"    # Before flood (dry baseline)
BEFORE_END    = "2024-01-31"
AFTER_START   = "2024-02-01"    # During/after flood event
AFTER_END     = "2024-02-28"
OUTPUT_FLOOD  = r"C:\GIS\outputs\flood_extent.tif"
# --------------------

ee.Initialize(project=GEE_PROJECT)
Map = geemap.Map()

aoi = geemap.geocode(LOCATION).geometry()

# Load Sentinel-1 SAR
s1 = ee.ImageCollection("COPERNICUS/S1_GRD").filterBounds(aoi)

before = (s1.filterDate(BEFORE_START, BEFORE_END)
            .filter(ee.Filter.eq("instrumentMode", "IW"))
            .select("VV").mosaic().focal_mean(radius=50, kernelType="circle", units="meters"))

after = (s1.filterDate(AFTER_START, AFTER_END)
           .filter(ee.Filter.eq("instrumentMode", "IW"))
           .select("VV").mosaic().focal_mean(radius=50, kernelType="circle", units="meters"))

# Flood = backscatter dropped > 3 dB
diff = before.subtract(after)
flood = diff.gt(3).selfMask().clip(aoi)

# Remove false positives: permanent water
permanent_water = (ee.ImageCollection("JRC/GSW1_4/GlobalSurfaceWater")
                   .first().select("seasonality").gte(10).unmask(0))
flood_clean = flood.where(permanent_water.eq(1), 0).selfMask()

# Visualize
Map.centerObject(aoi, 10)
Map.addLayer(before, {"min": -25, "max": 0}, "SAR Before", False)
Map.addLayer(after,  {"min": -25, "max": 0}, "SAR After", False)
Map.addLayer(flood_clean, {"palette": "blue"}, "Flood Extent")

# Flood area in hectares
area_ha = (flood_clean.multiply(ee.Image.pixelArea()).divide(10000)
           .reduceRegion(reducer=ee.Reducer.sum(), geometry=aoi, scale=10,
                         bestEffort=True).getInfo())
print(f"✓ Flooded area: {area_ha.get('VV', 0):.0f} hectares")

geemap.ee_export_image(flood_clean, filename=OUTPUT_FLOOD, scale=10,
                       region=aoi, file_per_band=False)
Map
```

---

## Template 3 — Land Cover Classification (Dynamic World)

**What it makes**: 9-class land cover map (trees, crops, water, buildings, etc.) — no training needed.

```python
# ============================================================
# TEMPLATE 3: LAND COVER — DYNAMIC WORLD (Near Real-Time)
# Resolution: 10m | 9 classes | Near real-time
# ============================================================
import ee
import geemap

# --- CHANGE THESE ---
GEE_PROJECT = "your-gee-project-id"
LOCATION    = "Bandung, Indonesia"
YEAR        = 2024
OUTPUT_FILE = r"C:\GIS\outputs\landcover_bandung_2024.tif"
# --------------------

ee.Initialize(project=GEE_PROJECT)
Map = geemap.Map()

aoi = geemap.geocode(LOCATION).geometry()

# Dynamic World — probability-based land cover
dw = (ee.ImageCollection("GOOGLE/DYNAMICWORLD/V1")
      .filterDate(f"{YEAR}-01-01", f"{YEAR}-12-31")
      .filterBounds(aoi)
      .select("label")
      .mode()    # Most frequent class across the year
      .clip(aoi))

# Official Dynamic World palette and class names
DW_PALETTE = ["#419bdf", "#397d49", "#88b053", "#7a87c6",
              "#e49635", "#dfc35a", "#c4281b", "#a59b8f", "#b39fe1"]
DW_CLASSES  = ["Water", "Trees", "Grass", "Flooded veg",
               "Crops", "Shrub/Scrub", "Built area", "Bare ground", "Snow/Ice"]

Map.centerObject(aoi, 11)
Map.addLayer(dw, {"min": 0, "max": 8, "palette": DW_PALETTE}, "Land Cover 2024")
Map.add_legend(title="Land Cover", labels=DW_CLASSES, colors=DW_PALETTE)

# Area by class (hectares)
area = (dw.eq(ee.List.sequence(0, 8))
          .multiply(ee.Image.pixelArea()).divide(10000)
          .reduceRegion(ee.Reducer.sum(), aoi, 10, bestEffort=True).getInfo())

print("\n=== Land Cover Area (hectares) ===")
for i, name in enumerate(DW_CLASSES):
    ha = area.get(f"label_{i}", area.get("label", 0))
    print(f"  {name}: {ha:.0f} ha")

geemap.ee_export_image(dw, filename=OUTPUT_FILE, scale=10, region=aoi)
Map
```

---

## Template 4 — Forest Loss Detection (Hansen GFC)

**What it makes**: Year-by-year forest loss map since 2001, with loss area statistics.

```python
# ============================================================
# TEMPLATE 4: FOREST LOSS — Hansen Global Forest Change
# Resolution: 30m | Coverage: 2001–2023
# ============================================================
import ee
import geemap

# --- CHANGE THESE ---
GEE_PROJECT  = "your-gee-project-id"
LOCATION     = "Kalimantan, Indonesia"   # Or country/province name
START_YEAR   = 2015    # 1 = 2001, 23 = 2023
END_YEAR     = 2023
OUTPUT_FILE  = r"C:\GIS\outputs\forest_loss_kalimantan.tif"
# --------------------

ee.Initialize(project=GEE_PROJECT)
Map = geemap.Map()

aoi = geemap.geocode(LOCATION).geometry()

# Hansen Global Forest Change
gfc = ee.Image("UMD/hansen/global_forest_change_2023_v1_11")
tree_cover_2000 = gfc.select("treecover2000")
loss_year       = gfc.select("lossyear")      # 1=2001 … 23=2023
loss_mask       = gfc.select("loss")

# Filter to selected year range (lossyear values: 1–23 for 2001–2023)
loss_period = loss_mask.updateMask(
    loss_year.gte(START_YEAR - 2000).And(loss_year.lte(END_YEAR - 2000))
).clip(aoi)

# Canopy cover baseline (>30% = forest)
forest_2000 = tree_cover_2000.gt(30).updateMask(tree_cover_2000.gt(30)).clip(aoi)

# Visualize
Map.centerObject(aoi, 8)
Map.addLayer(forest_2000, {"palette": ["006400"]}, "Forest 2000 baseline")
Map.addLayer(loss_year.updateMask(loss_mask).clip(aoi),
             {"min": START_YEAR-2000, "max": END_YEAR-2000,
              "palette": ["yellow", "orange", "red"]}, "Loss year")
Map.addLayer(loss_period, {"palette": ["FF0000"]}, f"Loss {START_YEAR}–{END_YEAR}")

# Total loss area
loss_ha = (loss_period.multiply(ee.Image.pixelArea()).divide(10000)
           .reduceRegion(ee.Reducer.sum(), aoi, 30, bestEffort=True).getInfo())
print(f"✓ Forest loss {START_YEAR}–{END_YEAR}: {loss_ha.get('loss', 0):.0f} hectares")

geemap.ee_export_image(loss_period, filename=OUTPUT_FILE, scale=30, region=aoi)
Map
```

---

## Template 5 — Urban Heat Island (Landsat LST)

**What it makes**: Land surface temperature map revealing hot urban cores vs cool green areas.

```python
# ============================================================
# TEMPLATE 5: URBAN HEAT ISLAND — Landsat 8/9 LST
# Resolution: 30m | Shows heat distribution in cities
# ============================================================
import ee
import geemap

# --- CHANGE THESE ---
GEE_PROJECT = "your-gee-project-id"
LOCATION    = "Surabaya, Indonesia"
START_DATE  = "2024-06-01"     # Dry season recommended for heat analysis
END_DATE    = "2024-09-30"
OUTPUT_FILE = r"C:\GIS\outputs\lst_surabaya_2024.tif"
# --------------------

ee.Initialize(project=GEE_PROJECT)
Map = geemap.Map()

aoi = geemap.geocode(LOCATION).geometry()

# Landsat 8/9 thermal band (Band 10)
def mask_landsat(image):
    qa = image.select("QA_PIXEL")
    return image.updateMask(qa.bitwiseAnd(1 << 3).eq(0).And(qa.bitwiseAnd(1 << 4).eq(0)))

def scale_landsat(image):
    optical = image.select("SR_B.").multiply(0.0000275).add(-0.2)
    thermal = image.select("ST_B10").multiply(0.00341802).add(149.0)
    return image.addBands(optical, None, True).addBands(thermal, None, True)

l89 = (ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
       .merge(ee.ImageCollection("LANDSAT/LC09/C02/T1_L2"))
       .filterDate(START_DATE, END_DATE)
       .filterBounds(aoi)
       .map(mask_landsat)
       .map(scale_landsat)
       .select("ST_B10")
       .median()
       .subtract(273.15)    # Kelvin → Celsius
       .clip(aoi))

# Visualize
vis_lst = {"min": 25, "max": 50, "palette": ["blue", "cyan", "yellow", "orange", "red"]}
Map.centerObject(aoi, 11)
Map.addLayer(l89, vis_lst, "Land Surface Temperature (°C)")
Map.add_colorbar(palette=vis_lst["palette"], vmin=vis_lst["min"], vmax=vis_lst["max"],
                 label="Temperature (°C)")

# Stats
stats = l89.reduceRegion(ee.Reducer.mean().combine(ee.Reducer.minMax(), None, True),
                          aoi, 30, bestEffort=True).getInfo()
print(f"✓ Mean LST: {stats.get('ST_B10_mean', 0):.1f}°C")
print(f"✓ Range: {stats.get('ST_B10_min', 0):.1f}°C – {stats.get('ST_B10_max', 0):.1f}°C")

geemap.ee_export_image(l89, filename=OUTPUT_FILE, scale=30, region=aoi)
Map
```

---

## Template 6 — Water Body Mapping (NDWI)

**What it makes**: Clean-water / turbid-water / dry-land classification using Sentinel-2.

```python
# ============================================================
# TEMPLATE 6: WATER BODY MAPPING — NDWI (Sentinel-2)
# Resolution: 10m | Identifies lakes, rivers, flooded fields
# ============================================================
import ee
import geemap

# --- CHANGE THESE ---
GEE_PROJECT = "your-gee-project-id"
LOCATION    = "Lake Toba, North Sumatra, Indonesia"
START_DATE  = "2024-01-01"
END_DATE    = "2024-12-31"
OUTPUT_FILE = r"C:\GIS\outputs\water_toba_2024.tif"
NDWI_THRESHOLD = 0.0    # Values above this = water (-0.2 to 0.2 is typical)
# --------------------

ee.Initialize(project=GEE_PROJECT)
Map = geemap.Map()

aoi = geemap.geocode(LOCATION).geometry()

def mask_s2(image):
    qa = image.select("QA60")
    cloud_mask = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
    return image.updateMask(cloud_mask).divide(10000)

s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
      .filterDate(START_DATE, END_DATE)
      .filterBounds(aoi)
      .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
      .map(mask_s2).median().clip(aoi))

# MNDWI (Modified NDWI — better for open water)
mndwi = s2.normalizedDifference(["B3", "B11"]).rename("MNDWI")
ndwi  = s2.normalizedDifference(["B3", "B8"]).rename("NDWI")

# Water classification
water = mndwi.gt(NDWI_THRESHOLD).selfMask()

# Visualize
Map.centerObject(aoi, 11)
Map.addLayer(s2, {"bands": ["B4", "B3", "B2"], "min": 0, "max": 0.3}, "True Color", False)
Map.addLayer(mndwi, {"min": -0.5, "max": 0.5,
             "palette": ["brown", "white", "blue"]}, "MNDWI")
Map.addLayer(water, {"palette": ["0000FF"]}, "Water bodies")
Map.add_colorbar(palette=["brown", "white", "blue"], vmin=-0.5, vmax=0.5,
                 label="MNDWI (water index)")

# Water area
area_ha = (water.multiply(ee.Image.pixelArea()).divide(10000)
           .reduceRegion(ee.Reducer.sum(), aoi, 10, bestEffort=True).getInfo())
print(f"✓ Water area: {area_ha.get('MNDWI', 0):.0f} hectares")

geemap.ee_export_image(mndwi, filename=OUTPUT_FILE, scale=10, region=aoi)
Map
```

---

## Template 7 — Multi-Year NDVI Time Series (Chart)

**What it makes**: Line chart showing vegetation health change over multiple years for a region.

```python
# ============================================================
# TEMPLATE 7: NDVI TIME SERIES CHART
# Shows vegetation trend over years — droughts, deforestation
# ============================================================
import ee
import geemap
import matplotlib.pyplot as plt
import pandas as pd

# --- CHANGE THESE ---
GEE_PROJECT = "your-gee-project-id"
LOCATION    = "Gunung Kidul, Yogyakarta, Indonesia"
START_YEAR  = 2018
END_YEAR    = 2024
OUTPUT_PNG  = r"C:\GIS\outputs\ndvi_timeseries_chart.png"
# --------------------

ee.Initialize(project=GEE_PROJECT)

aoi = geemap.geocode(LOCATION).geometry()

def get_annual_ndvi(year):
    y = ee.Number(year)
    start = ee.Date.fromYMD(y, 1, 1)
    end   = ee.Date.fromYMD(y, 12, 31)

    def mask_s2(img):
        qa = img.select("QA60")
        mask = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
        return img.updateMask(mask).divide(10000)

    s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
          .filterDate(start, end).filterBounds(aoi)
          .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
          .map(mask_s2).median())

    ndvi = s2.normalizedDifference(["B8", "B4"]).rename("NDVI")
    mean = ndvi.reduceRegion(ee.Reducer.mean(), aoi, 30, bestEffort=True)
    return ee.Feature(None, {"year": year, "ndvi": mean.get("NDVI")})

# Compute for each year
years = list(range(START_YEAR, END_YEAR + 1))
fc = ee.FeatureCollection([get_annual_ndvi(y) for y in years])
data = fc.getInfo()["features"]

# Build dataframe and plot
df = pd.DataFrame([{"year": f["properties"]["year"],
                     "ndvi": f["properties"]["ndvi"]} for f in data])
df = df.sort_values("year")

fig, ax = plt.subplots(figsize=(10, 5))
ax.plot(df["year"], df["ndvi"], "o-", color="#2d8a4e", linewidth=2, markersize=8)
ax.fill_between(df["year"], df["ndvi"], alpha=0.15, color="#2d8a4e")
ax.set_xlabel("Year", fontsize=12)
ax.set_ylabel("Mean NDVI", fontsize=12)
ax.set_title(f"Annual NDVI Trend — {LOCATION}", fontsize=14, fontweight="bold")
ax.grid(True, alpha=0.3)
ax.set_ylim(0, 1)
plt.tight_layout()
plt.savefig(OUTPUT_PNG, dpi=150)
plt.show()

print("\n=== NDVI Values ===")
for _, row in df.iterrows():
    bar = "█" * int(row["ndvi"] * 30)
    print(f"  {int(row['year'])}: {row['ndvi']:.3f}  {bar}")
print(f"\n✓ Chart saved: {OUTPUT_PNG}")
```

---

## Template 8 — Export Multi-Band Stack to ArcGIS Pro

**What it makes**: Single multi-band GeoTIFF (RGB + NDVI + NDWI + NDBI) ready to open in ArcGIS Pro.

```python
# ============================================================
# TEMPLATE 8: MULTI-BAND STACK FOR ARCGIS PRO
# Creates one file with all indices for symbology in ArcPro
# ============================================================
import ee
import geemap

# --- CHANGE THESE ---
GEE_PROJECT = "your-gee-project-id"
LOCATION    = "Yogyakarta, Indonesia"
START_DATE  = "2024-06-01"
END_DATE    = "2024-09-30"
OUTPUT_FILE = r"C:\GIS\outputs\multiband_stack_yogya_2024.tif"
SCALE_M     = 10    # Meters per pixel (10 = full S2 res, 30 = faster)
# --------------------

ee.Initialize(project=GEE_PROJECT)
Map = geemap.Map()

aoi = geemap.geocode(LOCATION).geometry()

def mask_s2(image):
    qa = image.select("QA60")
    cloud_mask = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
    return image.updateMask(cloud_mask).divide(10000)

s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
      .filterDate(START_DATE, END_DATE)
      .filterBounds(aoi)
      .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
      .map(mask_s2).median().clip(aoi))

# Build all bands
red  = s2.select("B4")
green= s2.select("B3")
blue = s2.select("B2")
nir  = s2.select("B8")
swir = s2.select("B11")

ndvi  = s2.normalizedDifference(["B8", "B4"]).rename("NDVI")
ndwi  = s2.normalizedDifference(["B3", "B8"]).rename("NDWI")
mndwi = s2.normalizedDifference(["B3", "B11"]).rename("MNDWI")
ndbi  = s2.normalizedDifference(["B11", "B8"]).rename("NDBI")

# Stack all into one image
stack = (s2.select(["B4", "B3", "B2", "B8", "B11"])
           .rename(["Red", "Green", "Blue", "NIR", "SWIR"])
           .addBands([ndvi, ndwi, mndwi, ndbi]))

print("Band order in exported file:")
for i, name in enumerate(stack.bandNames().getInfo()):
    print(f"  Band {i+1}: {name}")

# Preview RGB
Map.centerObject(aoi, 11)
Map.addLayer(s2, {"bands": ["B4", "B3", "B2"], "min": 0, "max": 0.3}, "RGB")
Map.addLayer(ndvi, {"min": 0, "max": 0.8,
             "palette": ["white", "lightgreen", "darkgreen"]}, "NDVI")

# Export to single multi-band GeoTIFF
geemap.ee_export_image(stack, filename=OUTPUT_FILE, scale=SCALE_M,
                       region=aoi, file_per_band=False)
print(f"\n✓ Multi-band GeoTIFF exporting → {OUTPUT_FILE}")
print("   In ArcGIS Pro: Add Data → select this file → use Composite Band Renderer")
Map
```

---

## Template 9 — Bounding Box (No Geocoding Needed)

**What it makes**: Starter for any of the templates above when you have exact coordinates.

```python
# ============================================================
# TEMPLATE 9: CUSTOM BOUNDING BOX AOI
# Use when geocoding fails or you have exact coordinates
# ============================================================
import ee
import geemap

# --- CHANGE THESE (use your coordinates) ---
GEE_PROJECT = "your-gee-project-id"
LON_MIN = 110.2    # West edge longitude
LAT_MIN = -7.9     # South edge latitude
LON_MAX = 110.5    # East edge longitude
LAT_MAX = -7.7     # North edge latitude
# --------------------

ee.Initialize(project=GEE_PROJECT)
Map = geemap.Map()

# Create AOI from bounding box
aoi = ee.Geometry.BBox(LON_MIN, LAT_MIN, LON_MAX, LAT_MAX)

# Show on map
Map.centerObject(aoi, 12)
Map.addLayer(ee.Image().paint(aoi, 1, 3),
             {"palette": ["red"]}, "AOI boundary")

# Check area in km²
area_km2 = aoi.area(1).divide(1e6).getInfo()
print(f"✓ AOI area: {area_km2:.2f} km²")
print(f"✓ Bounding box: [{LON_MIN}, {LAT_MIN}, {LON_MAX}, {LAT_MAX}]")
print("   → Replace 'aoi = geemap.geocode(...).geometry()' in any template with this aoi")
Map
```

---

## Template 10 — ArcGIS Pro Direct Connection

**Use this template INSIDE ArcGIS Pro Notebooks only.**

```python
# ============================================================
# TEMPLATE 10: ArcGIS PRO NOTEBOOK STARTER
# Run INSIDE ArcGIS Pro → Notebooks → New Notebook
# Exports directly into your active ArcGIS Pro project
# ============================================================
import ee
import geemap
import arcpy
import os

# --- CHANGE THESE ---
GEE_PROJECT  = "your-gee-project-id"
LOCATION     = "Semarang, Central Java, Indonesia"
START_DATE   = "2024-01-01"
END_DATE     = "2024-12-31"
# Output goes into your ArcGIS Pro project's default geodatabase folder
OUTPUT_FOLDER = arcpy.env.workspace.replace(".gdb", "")
# --------------------

# Initialize GEE from ArcGIS Pro
ee.Initialize(project=GEE_PROJECT)
print(f"✓ GEE connected: {GEE_PROJECT}")
print(f"✓ ArcGIS output folder: {OUTPUT_FOLDER}")

# Use current map extent as AOI (if a layer is loaded)
try:
    aprx = arcpy.mp.ArcGISProject("CURRENT")
    active_map = aprx.activeMap
    # Get extent from first layer in map
    lyr = active_map.listLayers()[0]
    ext = lyr.getExtent()
    aoi = ee.Geometry.BBox(ext.XMin, ext.YMin, ext.XMax, ext.YMax)
    print(f"✓ AOI from ArcGIS Pro extent")
except Exception:
    # Fallback: geocode
    aoi = geemap.geocode(LOCATION).geometry()
    print(f"✓ AOI from geocode: {LOCATION}")

# Standard Sentinel-2 NDVI
def mask_s2(image):
    qa = image.select("QA60")
    return image.updateMask(
        qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
    ).divide(10000)

s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
      .filterDate(START_DATE, END_DATE)
      .filterBounds(aoi)
      .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
      .map(mask_s2).median().clip(aoi))

ndvi = s2.normalizedDifference(["B8", "B4"]).rename("NDVI")

# Export to folder ArcGIS Pro can read
out_file = os.path.join(OUTPUT_FOLDER, "ndvi_output.tif")
geemap.ee_export_image(ndvi, filename=out_file, scale=10, region=aoi)
print(f"✓ Exporting NDVI → {out_file}")

# Auto-add to ArcGIS Pro map (runs after export completes)
def add_to_arcgis_map(tif_path, layer_name="NDVI"):
    aprx = arcpy.mp.ArcGISProject("CURRENT")
    m = aprx.activeMap
    m.addDataFromPath(tif_path)
    lyr = m.listLayers(layer_name + "*")[0]
    print(f"✓ Added '{lyr.name}' to ArcGIS Pro map")

# Uncomment after export finishes:
# add_to_arcgis_map(out_file, "NDVI")
```

---

## One-Page Cheat Sheet

```
SENSOR SELECTION:
  Cloud cover?          → Sentinel-1 SAR (Template 2)
  High res (10m)?       → Sentinel-2 (Templates 1, 3, 6, 8)
  Thermal/temperature?  → Landsat 8/9 (Template 5)
  Continental scale?    → MODIS (500m-1km, swap ImageCollection ID)
  Forest change?        → Hansen GFC (Template 4)

ALWAYS:
  1. ee.Initialize(project="...")  ← before anything else
  2. filterBounds() before filterDate()  ← performance rule
  3. .clip(aoi) on final image  ← before export
  4. region=ee.Geometry (not dict)  ← export parameter

QUICK INDEX FORMULAS:
  NDVI  = (NIR - Red) / (NIR + Red)    → B8/B4   [Sentinel-2]
  NDWI  = (Green - NIR) / (Green+NIR)  → B3/B8
  MNDWI = (Green - SWIR) / (G+SWIR)   → B3/B11  [better water]
  NDBI  = (SWIR - NIR) / (SWIR+NIR)   → B11/B8  [built-up]
  NBR   = (NIR - SWIR2) / (NIR+SWIR2) → B8/B12  [fire severity]

EXPORT SCALE GUIDE:
  City    →  10–30 m  (Sentinel-2/Landsat)
  Province→  30–100 m
  Country → 100–500 m (MODIS or resampled)

COMMON ERRORS:
  "Not signed in"     → ee.Initialize(project="...") missing
  "Computation timed" → Increase scale= or add bestEffort=True
  "Too many pixels"   → Increase scale= value
  "No data in region" → Check filterBounds matches your AOI
```
