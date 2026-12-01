# Environmental Analysis Workflows

Complete, ready-to-run workflows for the most common planetary-scale analyses.
Each workflow includes: dataset selection rationale, full code, visualization params, and ArcGIS Pro export.

---

## Workflow 1 — Vegetation Health (NDVI)

**When to use**: Monitoring crops, forests, grasslands, drought impact, seasonal greenness

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
# CHANGE THESE
CITY_OR_COUNTRY = 'Nairobi, Kenya'   # or use coordinates below
START_DATE = '2023-06-01'
END_DATE   = '2023-08-31'
EXPORT_PATH = r'C:\Users\YourName\Downloads\ndvi_result.tif'
# ============================================================

# Get area from place name (easy for non-coders)
aoi = geemap.geocode(CITY_OR_COUNTRY).geometry().buffer(10000)  # 10km buffer

# Load Sentinel-2 and compute NDVI
s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterDate(START_DATE, END_DATE) \
    .filterBounds(aoi) \
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
    .median()

ndvi = s2.normalizedDifference(['B8', 'B4']).rename('NDVI')

# Visualize
Map = geemap.Map()
Map.centerObject(aoi, zoom=11)
Map.addLayer(aoi, {}, 'Study Area', opacity=0.3)
Map.addLayer(ndvi, {
    'min': -0.1, 'max': 0.8,
    'palette': ['#d73027', '#fc8d59', '#fee090', '#91cf60', '#1a9850']
}, 'NDVI')
Map.addColorbar({'min': -0.1, 'max': 0.8,
    'palette': ['#d73027', '#fc8d59', '#fee090', '#91cf60', '#1a9850']},
    label='NDVI (vegetation health)')
Map.add_text(text='Low NDVI = bare/stressed  |  High NDVI = healthy vegetation',
             position='bottomright')

# Export for ArcGIS Pro
geemap.ee_export_image(ndvi, filename=EXPORT_PATH, scale=10, region=aoi)
print(f"✅ Exported to {EXPORT_PATH} — drag into ArcGIS Pro!")
Map
```

**Interpreting NDVI values:**
- < 0.0: Water, clouds, bare rock
- 0.0–0.2: Bare soil, dry vegetation
- 0.2–0.4: Sparse vegetation / shrubs
- 0.4–0.6: Moderate vegetation / crops
- 0.6–0.8: Dense healthy vegetation / forest
- > 0.8: Very dense tropical forest

---

## Workflow 2 — Land Cover Classification

**When to use**: Mapping urban vs rural, monitoring deforestation, planning land use

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
LOCATION = 'Jakarta, Indonesia'
YEAR = 2023
EXPORT_PATH = r'C:\Users\YourName\Downloads\landcover.tif'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(20000)

# Dynamic World — near real-time 10m land cover
dw = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1') \
    .filterDate(f'{YEAR}-01-01', f'{YEAR}-12-31') \
    .filterBounds(aoi) \
    .mode()  # Most frequent class per pixel

label = dw.select('label')

# Official Dynamic World color scheme
DW_COLORS = [
    '#419BDF',  # 0: water
    '#397D49',  # 1: trees
    '#88B053',  # 2: grass
    '#7A87C6',  # 3: flooded vegetation
    '#E49635',  # 4: crops
    '#DFC35A',  # 5: shrub & scrub
    '#C4281B',  # 6: built
    '#A59B8F',  # 7: bare
    '#B39FE1',  # 8: snow & ice
]
DW_NAMES = ['Water','Trees','Grass','Flooded Veg','Crops','Shrub','Built','Bare','Snow/Ice']

Map = geemap.Map()
Map.centerObject(aoi, zoom=11)
Map.addLayer(label, {
    'min': 0, 'max': 8,
    'palette': DW_COLORS
}, 'Land Cover 2023')
Map.add_legend(title='Land Cover', legend_dict=dict(zip(DW_NAMES, DW_COLORS)))

# Area statistics per class (great for reports)
area_stats = geemap.image_area_by_group(label, region=aoi, scale=100)
print("Area by land cover class (km²):")
print(area_stats)

geemap.ee_export_image(label, filename=EXPORT_PATH, scale=10, region=aoi)
print(f"✅ Exported to {EXPORT_PATH}")
Map
```

---

## Workflow 3 — Flood Mapping (SAR-based, works through clouds)

**When to use**: Disaster response, flood extent mapping after rain events, risk assessment

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
LOCATION = 'Dhaka, Bangladesh'
FLOOD_DATE_START = '2024-07-01'  # Date flood occurred
FLOOD_DATE_END   = '2024-07-30'
PRE_FLOOD_START  = '2024-05-01'  # Baseline before flood
PRE_FLOOD_END    = '2024-05-31'
EXPORT_PATH = r'C:\Users\YourName\Downloads\flood_extent.tif'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(25000)

# Sentinel-1 SAR (works through clouds — perfect for floods!)
def get_sar(start, end):
    return ee.ImageCollection('COPERNICUS/S1_GRD') \
        .filterBounds(aoi) \
        .filterDate(start, end) \
        .filter(ee.Filter.eq('instrumentMode', 'IW')) \
        .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV')) \
        .select('VV') \
        .mean()

before = get_sar(PRE_FLOOD_START, PRE_FLOOD_END)
after  = get_sar(FLOOD_DATE_START, FLOOD_DATE_END)

# Flood = decrease in SAR backscatter (water is smooth = low radar return)
flood_mask = after.lt(before.subtract(3))  # 3dB threshold

Map = geemap.Map()
Map.centerObject(aoi, zoom=10)
Map.addLayer(before, {'min': -25, 'max': 0}, 'SAR Before (Grayscale)')
Map.addLayer(after,  {'min': -25, 'max': 0}, 'SAR After (Grayscale)')
Map.addLayer(flood_mask.selfMask(), {'palette': ['0000FF']}, 'Flood Extent', opacity=0.7)

# Area calculation
flood_area = flood_mask.multiply(ee.Image.pixelArea()).reduceRegion(
    reducer=ee.Reducer.sum(), geometry=aoi, scale=10
).get('VV')
print(f"Estimated flood area: {ee.Number(flood_area).divide(1e6).getInfo():.2f} km²")

geemap.ee_export_image(flood_mask, filename=EXPORT_PATH, scale=10, region=aoi)
Map
```

---

## Workflow 4 — Urban Growth Detection (Change Detection)

**When to use**: Monitoring city expansion, infrastructure development, informal settlement growth

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
LOCATION = 'Ho Chi Minh City, Vietnam'
YEAR_1 = 2013   # Earlier year
YEAR_2 = 2023   # Recent year
EXPORT_PATH = r'C:\Users\YourName\Downloads\urban_growth.tif'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(20000)

def get_built_index(year):
    """Normalized Difference Built-up Index (NDBI) from Landsat"""
    landsat = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2') \
        .filterDate(f'{year}-01-01', f'{year}-12-31') \
        .filterBounds(aoi) \
        .filter(ee.Filter.lt('CLOUD_COVER', 20)) \
        .median()
    # Scale reflectance values
    optical = landsat.select(['SR_B2','SR_B3','SR_B4','SR_B5','SR_B6','SR_B7']) \
        .multiply(0.0000275).add(-0.2)
    ndbi = optical.normalizedDifference(['SR_B6', 'SR_B5']).rename('NDBI')
    ndvi = optical.normalizedDifference(['SR_B5', 'SR_B4']).rename('NDVI')
    # Urban index: NDBI > NDVI typically indicates built-up
    return ndbi.subtract(ndvi).rename('urban_index')

t1 = get_built_index(YEAR_1)
t2 = get_built_index(YEAR_2)
change = t2.subtract(t1)

# Classify: new urban (positive change > threshold)
new_urban = change.gt(0.1)

Map = geemap.Map()
Map.centerObject(aoi, zoom=11)
Map.addLayer(t1, {'min': -0.5, 'max': 0.5, 'palette': ['blue','white','red']}, f'Urban Index {YEAR_1}')
Map.addLayer(t2, {'min': -0.5, 'max': 0.5, 'palette': ['blue','white','red']}, f'Urban Index {YEAR_2}')
Map.addLayer(new_urban.selfMask(), {'palette': ['FF0000']}, f'New Urban {YEAR_1}→{YEAR_2}', opacity=0.8)

area_km2 = new_urban.multiply(ee.Image.pixelArea()) \
    .reduceRegion(ee.Reducer.sum(), aoi, 30).get('urban_index')
print(f"New urban area: {ee.Number(area_km2).divide(1e6).getInfo():.2f} km²")

geemap.ee_export_image(new_urban, filename=EXPORT_PATH, scale=30, region=aoi)
Map
```

---

## Workflow 5 — Climate / Rainfall Analysis

**When to use**: Drought monitoring, seasonal rainfall patterns, climate trend analysis

```python
import ee
import geemap
import pandas as pd
import matplotlib.pyplot as plt

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
LOCATION = 'Sahel Region, Niger'
START_YEAR = 2015
END_YEAR   = 2024
EXPORT_CSV = r'C:\Users\YourName\Downloads\rainfall_trend.csv'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(50000)

# CHIRPS daily rainfall → monthly totals
chirps = ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY') \
    .filterBounds(aoi) \
    .filterDate(f'{START_YEAR}-01-01', f'{END_YEAR}-12-31')

def monthly_total(year, month):
    monthly = chirps.filterDate(
        ee.Date.fromYMD(year, month, 1),
        ee.Date.fromYMD(year, month, 1).advance(1, 'month')
    ).sum()
    mean_rain = monthly.reduceRegion(ee.Reducer.mean(), aoi, 5000).get('precipitation')
    return ee.Feature(None, {'year': year, 'month': month, 'rainfall_mm': mean_rain})

# Build time series
records = []
for year in range(START_YEAR, END_YEAR + 1):
    for month in range(1, 13):
        feat = monthly_total(year, month).getInfo()
        records.append({
            'year': feat['properties']['year'],
            'month': feat['properties']['month'],
            'rainfall_mm': feat['properties']['rainfall_mm']
        })

df = pd.DataFrame(records)
df['date'] = pd.to_datetime(df[['year','month']].assign(day=1))
df.to_csv(EXPORT_CSV, index=False)

# Plot
fig, ax = plt.subplots(figsize=(14, 5))
ax.bar(df['date'], df['rainfall_mm'], width=25, color='steelblue', alpha=0.8)
ax.set_title(f'Monthly Rainfall — {LOCATION} ({START_YEAR}–{END_YEAR})')
ax.set_ylabel('Rainfall (mm)')
ax.set_xlabel('Date')
plt.tight_layout()
plt.savefig(EXPORT_CSV.replace('.csv', '_chart.png'), dpi=150)
plt.show()
print(f"✅ Data saved to {EXPORT_CSV}")
```

---

## Workflow 6 — Forest Loss Monitoring

**When to use**: Deforestation tracking, carbon stock assessment, conservation monitoring

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
LOCATION = 'Amazon, Brazil'
LOSS_YEAR_FROM = 2015   # Show forest lost since this year
LOSS_YEAR_TO   = 2023
EXPORT_PATH = r'C:\Users\YourName\Downloads\forest_loss.tif'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(100000)

# Hansen Global Forest Change
gfc = ee.Image('UMD/hansen/global_forest_change_2023_v1_11')

# Forest cover in year 2000 baseline
tree_cover_2000 = gfc.select('treecover2000')
# Year of loss (1=2001, 15=2015, 23=2023...)
loss_year = gfc.select('lossyear')
# Loss mask
loss = gfc.select('loss')

# Filter to specific time period
loss_in_period = loss.And(
    loss_year.gte(LOSS_YEAR_FROM - 2000).And(loss_year.lte(LOSS_YEAR_TO - 2000))
)

# Calculate area
loss_area_km2 = loss_in_period.multiply(ee.Image.pixelArea()) \
    .reduceRegion(ee.Reducer.sum(), aoi, 30).get('loss')

Map = geemap.Map()
Map.centerObject(aoi, zoom=8)
Map.addLayer(tree_cover_2000, {
    'min': 0, 'max': 100,
    'palette': ['white', '#006400']
}, 'Forest Cover 2000', opacity=0.7)
Map.addLayer(loss_in_period.selfMask(), {
    'palette': ['FF0000']
}, f'Forest Loss {LOSS_YEAR_FROM}–{LOSS_YEAR_TO}', opacity=0.9)

print(f"Forest loss {LOSS_YEAR_FROM}–{LOSS_YEAR_TO}: "
      f"{ee.Number(loss_area_km2).divide(1e6).getInfo():.1f} km²")

geemap.ee_export_image(loss_in_period, filename=EXPORT_PATH, scale=30, region=aoi)
Map
```

---

## Workflow 7 — Time-Lapse / Animation Export

**When to use**: Visualizing seasonal change, urban growth, glacier retreat for presentations

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
LOCATION   = 'Dubai, UAE'
START_YEAR = 2010
END_YEAR   = 2023
OUTPUT_GIF = r'C:\Users\YourName\Downloads\dubai_growth.gif'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(15000)

# Annual Landsat composites
images = []
for year in range(START_YEAR, END_YEAR + 1):
    img = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2') \
        .filterDate(f'{year}-01-01', f'{year}-12-31') \
        .filterBounds(aoi) \
        .filter(ee.Filter.lt('CLOUD_COVER', 20)) \
        .median() \
        .select(['SR_B4','SR_B3','SR_B2']) \
        .multiply(0.0000275).add(-0.2)
    images.append(img)

collection = ee.ImageCollection(images)

# Export as GIF
geemap.download_ee_video(
    collection,
    vis_params={'min': 0.02, 'max': 0.4, 'gamma': 1.3},
    filename=OUTPUT_GIF,
    framesPerSecond=2,
    region=aoi,
    scale=30
)
print(f"✅ Timelapse saved to {OUTPUT_GIF}")
```

---

## Quick Index Computation Reference

```python
# After loading Sentinel-2 (s2) or Landsat (ls8), use these:

# Vegetation indices
ndvi  = s2.normalizedDifference(['B8', 'B4'])    # Sentinel-2
evi   = s2.expression('2.5*(NIR-RED)/(NIR+6*RED-7.5*BLUE+1)',
                      {'NIR': s2.select('B8'), 'RED': s2.select('B4'), 'BLUE': s2.select('B2')})

# Water
ndwi  = s2.normalizedDifference(['B3', 'B8'])    # Open water (McFeeters)
mndwi = s2.normalizedDifference(['B3', 'B11'])   # Modified (Xu) — better in urban

# Built-up
ndbi  = s2.normalizedDifference(['B11', 'B8'])   # Built-up index

# Bare soil
bsi   = s2.expression('((SWIR1+RED)-(NIR+BLUE))/((SWIR1+RED)+(NIR+BLUE))',
                      {'SWIR1': s2.select('B11'), 'RED': s2.select('B4'),
                       'NIR': s2.select('B8'), 'BLUE': s2.select('B2')})

# Fire / burn scar
nbr   = s2.normalizedDifference(['B8', 'B12'])   # Normalized Burn Ratio
```

---

## Workflow 8 — Fire Severity Mapping (dNBR)

**When to use**: Post-fire damage assessment, reforestation planning, insurance, emergency management

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
LOCATION         = 'Greek Islands, Greece'
PRE_FIRE_START   = '2023-05-01'
PRE_FIRE_END     = '2023-06-30'
POST_FIRE_START  = '2023-08-15'
POST_FIRE_END    = '2023-10-15'
EXPORT_PATH      = r'C:\Users\YourName\Downloads\fire_severity.tif'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(30000)

def get_nbr(start, end):
    s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
        .filterDate(start, end).filterBounds(aoi) \
        .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
        .map(lambda img: img.divide(10000)) \
        .median()
    return s2.normalizedDifference(['B8', 'B12']).rename('NBR')

nbr_pre  = get_nbr(PRE_FIRE_START, PRE_FIRE_END)
nbr_post = get_nbr(POST_FIRE_START, POST_FIRE_END)

# dNBR = NBR_pre - NBR_post (positive = burned, higher = more severe)
dnbr = nbr_pre.subtract(nbr_post).rename('dNBR')

# USGS burn severity classification
# < -0.1: Enhanced regrowth | -0.1–0.1: Unburned | 0.1–0.27: Low
# 0.27–0.66: Moderate | > 0.66: High severity
SEVERITY_VIS = {
    'min': -0.1, 'max': 1.3,
    'palette': ['#7a8737', '#acbe4d', '#0ae042', '#fff70b',
                '#ffaf38', '#ff641b', '#a41fd6']
}

burned_area = dnbr.gt(0.1)  # threshold: any burn vs no burn
burned_km2  = burned_area.multiply(ee.Image.pixelArea()) \
    .reduceRegion(ee.Reducer.sum(), aoi, 10).get('dNBR')

Map = geemap.Map()
Map.centerObject(aoi, zoom=10)
Map.addLayer(nbr_pre,  {'min': -0.3, 'max': 0.9, 'palette': ['red','white','green']}, 'NBR Pre-Fire')
Map.addLayer(nbr_post, {'min': -0.3, 'max': 0.9, 'palette': ['red','white','green']}, 'NBR Post-Fire')
Map.addLayer(dnbr, SEVERITY_VIS, 'Burn Severity (dNBR)')

print(f"Total burned area: {ee.Number(burned_km2).divide(1e6).getInfo():.1f} km²")
geemap.ee_export_image(dnbr, filename=EXPORT_PATH, scale=10, region=aoi)
Map
```

---

## Workflow 9 — Air Quality Monitoring (NO2 / PM2.5)

**When to use**: Urban pollution monitoring, industrial emissions, COVID lockdown studies, health impact assessment

```python
import ee
import geemap
import pandas as pd
import matplotlib.pyplot as plt

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
CITY        = 'Delhi, India'
START_DATE  = '2023-01-01'
END_DATE    = '2023-12-31'
# ============================================================

aoi = geemap.geocode(CITY).geometry().buffer(30000)

# Sentinel-5P NO2 (tropospheric column)
no2 = ee.ImageCollection('COPERNICUS/S5P/OFFL/L3_NO2') \
    .filterDate(START_DATE, END_DATE) \
    .filterBounds(aoi) \
    .select('nitrogendioxide_tropospheric_column') \
    .mean() \
    .multiply(1e6)  # Convert mol/m² to µmol/m² for readable numbers

# Aerosol Index (proxy for PM2.5)
aerosol = ee.ImageCollection('COPERNICUS/S5P/OFFL/L3_AER_AI') \
    .filterDate(START_DATE, END_DATE) \
    .filterBounds(aoi) \
    .select('absorbing_aerosol_index') \
    .mean()

# Monthly NO2 time series
months = list(range(1, 13))
def monthly_no2(month):
    m = ee.Number(month)
    img = ee.ImageCollection('COPERNICUS/S5P/OFFL/L3_NO2') \
        .filterDate(ee.Date.fromYMD(2023, m, 1),
                    ee.Date.fromYMD(2023, m, 1).advance(1, 'month')) \
        .filterBounds(aoi) \
        .select('nitrogendioxide_tropospheric_column') \
        .mean().multiply(1e6)
    val = img.reduceRegion(ee.Reducer.mean(), aoi, 3500).get('nitrogendioxide_tropospheric_column')
    return ee.Feature(None, {'month': month, 'NO2_umol_m2': val})

monthly = ee.FeatureCollection([monthly_no2(m) for m in months])
df = geemap.ee_to_df(monthly)

fig, ax = plt.subplots(figsize=(10, 4))
ax.bar(df['month'], df['NO2_umol_m2'], color='steelblue')
ax.set_xticks(range(1,13))
ax.set_xticklabels(['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'])
ax.set_ylabel('NO2 (µmol/m²)')
ax.set_title(f'Monthly NO2 Concentration — {CITY} 2023')
plt.tight_layout()
plt.savefig('no2_monthly.png', dpi=150)

Map = geemap.Map()
Map.centerObject(aoi, zoom=10)
Map.addLayer(no2, {'min': 0, 'max': 200,
    'palette': ['#f7fbff','#c6dbef','#6baed6','#2171b5','#08519c','#08306b']},
    'Annual Mean NO2 (µmol/m²)')
Map
```

---

## Workflow 10 — Drought Monitoring

**When to use**: Agricultural drought assessment, pasture conditions, food security monitoring

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
LOCATION   = 'Tigray Region, Ethiopia'
YEAR       = 2023
BASELINE_START = '2001-01-01'
BASELINE_END   = '2020-12-31'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(50000)

# Method 1: VCI (Vegetation Condition Index)
# VCI = (NDVI - NDVI_min) / (NDVI_max - NDVI_min) × 100
# VCI < 35 = drought, VCI > 60 = good conditions

ndvi_col = ee.ImageCollection('MODIS/061/MOD13Q1') \
    .select('NDVI').map(lambda img: img.multiply(0.0001))

# Long-term max and min NDVI (historical baseline)
ndvi_max = ndvi_col.filterDate(BASELINE_START, BASELINE_END) \
    .filterBounds(aoi).max()
ndvi_min = ndvi_col.filterDate(BASELINE_START, BASELINE_END) \
    .filterBounds(aoi).min()

# Current year NDVI
ndvi_current = ndvi_col.filterDate(f'{YEAR}-01-01', f'{YEAR}-12-31') \
    .filterBounds(aoi).mean()

# VCI
vci = ndvi_current.subtract(ndvi_min) \
    .divide(ndvi_max.subtract(ndvi_min)) \
    .multiply(100) \
    .rename('VCI')

# Method 2: SPI (Standardized Precipitation Index) from CHIRPS
rainfall = ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY') \
    .filterBounds(aoi) \
    .filterDate(f'{YEAR}-01-01', f'{YEAR}-12-31') \
    .sum()  # Annual total

baseline_mean = ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY') \
    .filterBounds(aoi) \
    .filterDate(BASELINE_START, BASELINE_END) \
    .map(lambda img: img.set('year', img.date().get('year'))) \
    .select('precipitation')

# Annual totals for baseline
years = ee.List.sequence(2001, 2020)
def annual_total(year):
    return ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY') \
        .filterBounds(aoi) \
        .filterDate(ee.Date.fromYMD(year, 1, 1), ee.Date.fromYMD(year, 12, 31)) \
        .sum()

annual_baseline = ee.ImageCollection(years.map(annual_total))
baseline_mean_annual = annual_baseline.mean()
baseline_std_annual  = annual_baseline.reduce(ee.Reducer.stdDev())

spi = rainfall.subtract(baseline_mean_annual) \
    .divide(baseline_std_annual) \
    .rename('SPI')

Map = geemap.Map()
Map.centerObject(aoi, zoom=8)
Map.addLayer(vci, {
    'min': 0, 'max': 100,
    'palette': ['#d73027', '#fc8d59', '#fee090', '#91cf60', '#1a9850']
}, 'VCI (Drought Index)')
Map.addLayer(spi, {
    'min': -3, 'max': 3,
    'palette': ['#d73027', '#fc8d59', '#ffffbf', '#74add1', '#313695']
}, 'SPI (Rainfall Anomaly)')
Map.addColorbar({'min': 0, 'max': 100,
    'palette': ['#d73027', '#fc8d59', '#fee090', '#91cf60', '#1a9850']},
    label='VCI: 0=extreme drought, 100=no drought')
Map
```

---

## Workflow 11 — Water Quality (Turbidity / Chlorophyll)

**When to use**: Lake/reservoir quality monitoring, algal blooms, coastal eutrophication, sedimentation

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
WATER_BODY  = 'Lake Victoria, Uganda'
START_DATE  = '2023-01-01'
END_DATE    = '2023-12-31'
# ============================================================

aoi = geemap.geocode(WATER_BODY).geometry().buffer(5000)

# Sentinel-2: NDWI to isolate water first, then indices within water
composite = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterDate(START_DATE, END_DATE) \
    .filterBounds(aoi) \
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 10)) \
    .map(lambda img: img.divide(10000)) \
    .median()

# Water mask
water_mask = composite.normalizedDifference(['B3', 'B8']).gt(0.1)

# Turbidity proxy (NDTI = Normalized Difference Turbidity Index)
ndti = composite.normalizedDifference(['B4', 'B3']).rename('NDTI') \
    .updateMask(water_mask)
# High NDTI = turbid/red → sediment. Low NDTI = clear/blue water.

# Chlorophyll-a proxy (MCI = Maximum Chlorophyll Index)
mci = composite.select('B7') \
    .subtract(composite.select('B6')) \
    .subtract(composite.select('B8A').subtract(composite.select('B6')) \
    .multiply((783-740)/(865-740))) \
    .rename('MCI') \
    .updateMask(water_mask)
# Positive MCI = phytoplankton fluorescence peak = algal bloom risk

Map = geemap.Map()
Map.centerObject(aoi, zoom=10)
Map.addLayer(composite, {'bands':['B4','B3','B2'], 'min':0.02, 'max':0.12, 'gamma':1.3}, 'RGB')
Map.addLayer(ndti, {
    'min': -0.1, 'max': 0.3,
    'palette': ['#2166ac', '#4393c3', '#92c5de', '#fddbc7', '#d6604d', '#b2182b']
}, 'Water Turbidity (NDTI)')
Map.addLayer(mci, {
    'min': 0, 'max': 0.01,
    'palette': ['#f7fcf5', '#74c476', '#238b45', '#00441b']
}, 'Chlorophyll Proxy (MCI)')
Map
```

---

## Workflow 12 — Coastal and Shoreline Change

**When to use**: Erosion monitoring, sea level impact, mangrove loss, delta change

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
COAST       = 'Mekong Delta, Vietnam'
YEAR_EARLY  = 1990
YEAR_LATE   = 2023
# ============================================================

aoi = geemap.geocode(COAST).geometry().buffer(15000)

def get_water_extent(year):
    """Get water/land boundary for a given year using Landsat MNDWI."""
    if year < 1999:
        col_id = 'LANDSAT/LT05/C02/T1_L2'
        nir_band, swir_band = 'SR_B4', 'SR_B5'
    elif year < 2013:
        col_id = 'LANDSAT/LE07/C02/T1_L2'
        nir_band, swir_band = 'SR_B4', 'SR_B5'
    else:
        col_id = 'LANDSAT/LC08/C02/T1_L2'
        nir_band, swir_band = 'SR_B5', 'SR_B6'

    img = ee.ImageCollection(col_id) \
        .filterDate(f'{year}-01-01', f'{year}-12-31') \
        .filterBounds(aoi) \
        .filter(ee.Filter.lt('CLOUD_COVER', 20)) \
        .median() \
        .multiply(0.0000275).add(-0.2)
    mndwi = img.normalizedDifference(['SR_B3', swir_band])
    return mndwi.gt(0).rename('water')  # 1 = water, 0 = land

water_early = get_water_extent(YEAR_EARLY)
water_late  = get_water_extent(YEAR_LATE)

# Change: land gained = was water, now land; land lost = was land, now water
land_gained = water_early.And(water_late.Not()).rename('land_gained')  # Sea → Land (accretion)
land_lost   = water_early.Not().And(water_late).rename('land_lost')    # Land → Sea (erosion)

Map = geemap.Map()
Map.centerObject(aoi, zoom=10)
Map.addLayer(water_early.selfMask(), {'palette': ['0000FF']}, f'Water {YEAR_EARLY}', opacity=0.5)
Map.addLayer(water_late.selfMask(),  {'palette': ['00AAFF']}, f'Water {YEAR_LATE}', opacity=0.5)
Map.addLayer(land_gained.selfMask(), {'palette': ['00CC00']}, 'Land Gained (Accretion)', opacity=0.9)
Map.addLayer(land_lost.selfMask(),   {'palette': ['FF0000']}, 'Land Lost (Erosion)', opacity=0.9)

for label, img in [('Land gained (km²)', land_gained), ('Land lost (km²)', land_lost)]:
    area = img.multiply(ee.Image.pixelArea()) \
        .reduceRegion(ee.Reducer.sum(), aoi, 30).values().get(0)
    print(f"{label}: {ee.Number(area).divide(1e6).getInfo():.1f}")

Map
```
