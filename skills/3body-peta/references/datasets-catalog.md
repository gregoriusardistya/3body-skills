# GEE Datasets Catalog — Complete Reference

## How to Use This Catalog

Each entry includes the exact GEE ID, native resolution, temporal range, exact band names, and a minimal load snippet. Always tell the user which dataset you chose and one sentence explaining why it fits their task.

---

## 1. OPTICAL SATELLITE IMAGERY

### Sentinel-2 MSI Surface Reflectance ← Default for most land analysis
```
GEE ID:   COPERNICUS/S2_SR_HARMONIZED   ← use this, NOT the deprecated COPERNICUS/S2_SR
Res:      10m (B2-B8,B8A), 20m (B11,B12), 60m (B1,B9)
Temporal: 2017-present | 5-day revisit (Sentinel-2A + 2B combined)
```
**Key bands:**
- B2=Blue(490nm), B3=Green(560nm), B4=Red(665nm) — RGB composite
- B5=Red Edge 1(705nm), B6=Red Edge 2(740nm), B7=Red Edge 3(783nm) — crop stress
- B8=NIR broad(842nm) — NDVI, EVI, water edges
- B8A=NIR narrow(865nm) — NDRE precision
- B11=SWIR1(1610nm) — NDBI built-up, MNDWI, BSI
- B12=SWIR2(2190nm) — NBR fire, geology
- QA60 — Cloud mask (bitwiseAnd bits 10=clouds, 11=cirrus)
- SCL — Scene Classification Layer (better cloud mask: keep classes 4,5,6,7)

```python
s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterDate(START, END).filterBounds(aoi) \
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20))
# Always apply mask_s2_clouds() from gee_toolkit.py before computing indices
```

---

### Landsat 9 C2 L2 ← Best Landsat for 2021-present
```
GEE ID:   LANDSAT/LC09/C02/T1_L2
Res:      30m multispectral, 100m thermal | 16-day revisit | 2021-present
```
Bands: SR_B2=Blue, SR_B3=Green, SR_B4=Red, SR_B5=NIR, SR_B6=SWIR1, SR_B7=SWIR2, ST_B10=Thermal, QA_PIXEL=mask

**Always scale:** `SR_B*.multiply(0.0000275).add(-0.2)` | Thermal: `ST_B10.multiply(0.00341802).add(149.0).subtract(273.15)` for Celsius

### Landsat 8 C2 L2
```
GEE ID:   LANDSAT/LC08/C02/T1_L2 | Same bands as LC09 | 2013-present
```

### Landsat 7 C2 L2 — WARNING: SLC-off failure May 2003
```
GEE ID:   LANDSAT/LE07/C02/T1_L2 | 1999-2022
CRITICAL: Striped data after May 31 2003. Pre-2003 is clean. Post-2003: use large-area stats only.
Bands:    SR_B1=Blue, SR_B2=Green, SR_B3=Red, SR_B4=NIR, SR_B5=SWIR1, SR_B7=SWIR2
```

### Landsat 5 C2 L2 — Historical back to 1984
```
GEE ID:   LANDSAT/LT05/C02/T1_L2 | 1984-2013 | Same band naming as L7
Note:     Essential for 30+ year change detection
```

### MODIS NDVI 16-day Composite ← Best for long-term vegetation trends
```
GEE ID:   MODIS/061/MOD13Q1
Res:      250m | 16-day | 2000-present
Bands:    NDVI (multiply by 0.0001 to get real value -1 to 1), EVI, SummaryQA
Note:     Pre-computed NDVI optimized for compositing — use for trend analysis not single-scene
```

### MODIS Land Surface Temperature
```
GEE ID:   MODIS/061/MOD11A1
Res:      1km | Daily | 2000-present
Bands:    LST_Day_1km (scale 0.02 = Kelvin, subtract 273.15 for Celsius), LST_Night_1km
Use:      Urban heat island, drought, seasonal temperature analysis
```

### MODIS Terra Daily Surface Reflectance
```
GEE ID:   MODIS/061/MOD09GA
Res:      500m | Daily | 2000-present
Bands:    sur_refl_b01=Red, b02=NIR, b03=Blue, b04=Green, b06=SWIR1, b07=SWIR2
```

---

## 2. SYNTHETIC APERTURE RADAR (SAR)

SAR = active microwave radar. Works day/night, through clouds and smoke. Essential for flood mapping, soil moisture, forest biomass, subsidence.

### Sentinel-1 GRD ← Essential for flood, urban, under-cloud deforestation
```
GEE ID:   COPERNICUS/S1_GRD
Res:      10m (IW mode), 25m (EW mode) | 6-12 day revisit | 2014-present
Polarizations: VV = vertical/vertical (better for urban and water)
               VH = vertical/horizontal (better for vegetation)
```
```python
s1 = ee.ImageCollection('COPERNICUS/S1_GRD') \
    .filterBounds(aoi).filterDate(START, END) \
    .filter(ee.Filter.eq('instrumentMode', 'IW')) \
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV')) \
    .select(['VV', 'VH'])

# Values in dB (log scale):
# Open water: -25 to -15 dB (smooth = radar bounces away = low return)
# Crops/grass: -20 to -5 dB
# Urban/buildings: -5 to +5 dB (rough = high return)
# Forests: -15 to -5 dB
```
Speckle filter: `.map(lambda img: img.focal_mean(radius=1, kernelType='square'))`
Flood detection: `s1_after.lt(s1_before.subtract(3))` (3 dB drop = likely inundation)

### ALOS PALSAR-2 (L-band — penetrates forest canopy)
```
GEE IDs: JAXA/ALOS/PALSAR-2/Level2_2/ScanSAR (2015-present)
         JAXA/ALOS/PALSAR/YEARLY/SAR_EPOCH    (2007-2010 mosaics)
Res:     25m | 23.6cm wavelength penetrates dense canopy
Use:     Biomass estimation, beneath-canopy flooding, forest structure
```

---

## 3. DIGITAL ELEVATION MODELS

### Copernicus DEM GLO-30 ← Most accurate global DEM
```
GEE ID:   COPERNICUS/DEM/GLO30
Res:      30m | Global including poles | Type: ImageCollection (tile mosaic)
Bands:    DEM (elevation meters above WGS84 ellipsoid)
```
```python
dem = ee.ImageCollection('COPERNICUS/DEM/GLO30').mosaic().select('DEM')
slope     = ee.Terrain.slope(dem)
aspect    = ee.Terrain.aspect(dem)
hillshade = ee.Terrain.hillshade(dem)
```

### SRTM (NASA)
```
GEE ID:   USGS/SRTMGL1_003 | Res: 30m | Coverage: +-60deg lat only | Acquired Feb 2000
Note:     Voids in steep terrain and polar regions. Use NASADEM for void-filled version.
```

### NASADEM ← SRTM with void fill
```
GEE ID:   NASA/NASADEM_HGT/001
Bands:    elevation, num (number of measurements), swb (water body mask)
```

### ALOS AW3D30 (JAXA)
```
GEE ID:   JAXA/ALOS/AW3D30/V3_2 | Res: 30m | Global | Good at high latitudes
```

---

## 4. LAND COVER AND CHANGE DETECTION

### Dynamic World ← Best for current/near-real-time 10m land cover
```
GEE ID:   GOOGLE/DYNAMICWORLD/V1
Res:      10m | Near real-time (per Sentinel-2 pass) | 2015-present
Classes:  0=Water, 1=Trees, 2=Grass, 3=Flooded veg, 4=Crops,
          5=Shrub, 6=Built, 7=Bare, 8=Snow/Ice
Unique:   Probability bands for every class (water, trees, grass, etc.) not just a label
```
```python
dw = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1') \
    .filterDate(START, END).filterBounds(aoi)
label = dw.mode().select('label')             # Most frequent class
trees_prob = dw.mean().select('trees')        # Average probability of trees (0-1)
```
Official colors: Water=#419BDF, Trees=#397D49, Grass=#88B053, Flooded=#7A87C6,
                 Crops=#E49635, Shrub=#DFC35A, Built=#C4281B, Bare=#A59B8F, Snow=#B39FE1

### ESA WorldCover 2021
```
GEE ID:   ESA/WorldCover/v200 | Res: 10m | Type: static 2021
Classes:  Tree cover, Shrubland, Grassland, Cropland, Built-up, Bare,
          Snow/ice, Open water, Herbaceous wetland, Mangroves, Moss/lichen
```

### MODIS Land Cover Annual
```
GEE ID:   MODIS/061/MCD12Q1 | Res: 500m | Annual 2001-present
Bands:    LC_Type1 (IGBP 17 classes), LC_Type2 (UMD), LC_Type5 (PFT)
Use:      Multi-decade annual land cover trend analysis
```

### Hansen Global Forest Change ← Gold standard for deforestation monitoring
```
GEE ID:   UMD/hansen/global_forest_change_2023_v1_11
Type:     Image (single multi-band asset)
Res:      30m | Updated annually
Bands:    treecover2000 (% tree cover in year 2000)
          lossyear (1=2001 loss, 2=2002, ..., 23=2023)
          loss (binary 1 = forest loss detected)
          gain (forest gain 2000-2012 only)
          datamask (1=land, 2=permanent water)
```
```python
gfc = ee.Image('UMD/hansen/global_forest_change_2023_v1_11')
loss_since_2015 = gfc.select('loss').And(
    gfc.select('lossyear').gte(15).And(gfc.select('lossyear').lte(23))
)
```

---

## 5. CLIMATE, WEATHER, HYDROLOGY

### ERA5 Land Daily ← Best general climate reanalysis
```
GEE ID:   ECMWF/ERA5_LAND/DAILY_AGGR
Res:      9km | Daily | 1950-present
Key vars: temperature_2m (Kelvin, subtract 273.15 for Celsius)
          total_precipitation_sum (m/day, multiply 1000 for mm)
          u_component_of_wind_10m, v_component_of_wind_10m (m/s)
          surface_pressure (Pa), leaf_area_index_high/low_vegetation
```

### CHIRPS Rainfall ← Best for tropical/developing regions
```
GEE ID:   UCSB-CHG/CHIRPS/DAILY
Res:      5km | Daily 1981-present | Coverage: +-50deg latitude
Bands:    precipitation (mm/day) | ~2 week lag
Note:     Outperforms ERA5 for Africa, South/Southeast Asia, Latin America
```

### TerraClimate ← 60-year monthly multi-variable archive
```
GEE ID:   IDAHO_EPSCOR/TERRACLIMATE
Res:      4km | Monthly | 1958-present
Key vars: pr (precip mm), tmmx/tmmn (x0.1 = Celsius max/min temp)
          pdsi (Palmer Drought Severity Index — negative = drought)
          def (climatic water deficit), aet (actual ET mm), ro (runoff mm)
          soil (soil moisture mm), vpd (vapor pressure deficit kPa)
```

### SMAP Soil Moisture (NASA)
```
GEE ID:   NASA_USDA/HSL/SMAP10KM_soil_moisture
Res:      10km | 3-day | 2015-present
Bands:    ssm (surface 0-5cm m3/m3), susm (subsurface 0-100cm), smp (profile)
```

### JRC Global Surface Water ← 37-year water presence record
```
GEE ID:   JRC/GSW1_4/GlobalSurfaceWater
Res:      30m | 1984-2021
Bands:    occurrence (% time with water), change_abs, seasonality (months/yr with water)
          recurrence (fraction of years with water), transition, max_extent
Note:     Must-have reference for any flood risk or wetland analysis
```

---

## 6. FIRE AND NATURAL HAZARDS

### VIIRS Active Fire NRT ← Best current fire detection
```
GEE ID:   NASA/VIIRS/002/VNP14IMGTDL_NRT
Res:      375m | Near-real-time | Type: FeatureCollection
Properties: latitude, longitude, bright_ti4, bright_ti5, frp (MW), confidence (nominal/high/low)
```

### MODIS Active Fire
```
GEE ID:   MODIS/061/MOD14A1 | Res: 1km | Daily 2000-present
Bands:    FireMask (7=low confidence, 8=nominal, 9=high confidence fire)
```

### MODIS Burned Area
```
GEE ID:   MODIS/061/MCD64A1 | Res: 500m | Monthly 2000-present
Bands:    BurnDate (Julian day of burn), Uncertainty, QA
```

---

## 7. URBAN AND POPULATION

### GHSL (JRC) ← Best for multi-decade urbanization tracking
```
GEE IDs:  JRC/GHSL/P2023A/GHS_BUILT_S  (built surface m2, 10m, epochs 1975-2020)
          JRC/GHSL/P2023A/GHS_POP       (population count, 100m)
          JRC/GHSL/P2023A/GHS_SMOD      (urban/suburban/rural degree of urbanisation)
```

### WorldPop
```
GEE ID:   WorldPop/GP/100m/pop | Res: 100m | Annual 2000-2020
Note:     Disaggregated population — good for disaster impact assessment
```

### VIIRS Nighttime Lights
```
GEE ID:   NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG
Res:      463m | Monthly 2012-present
Bands:    avg_rad (nW/cm2/sr) — proxy for economic activity and electrification
```

---

## 8. ATMOSPHERE AND AIR QUALITY

### Sentinel-5P TROPOMI ← Only viable global air quality satellite
```
GEE IDs and primary band:
  NO2:     COPERNICUS/S5P/OFFL/L3_NO2  → nitrogendioxide_tropospheric_column (mol/m2)
  CO:      COPERNICUS/S5P/OFFL/L3_CO   → CO_column_number_density
  SO2:     COPERNICUS/S5P/OFFL/L3_SO2  → SO2_column_number_density
  O3:      COPERNICUS/S5P/OFFL/L3_O3   → O3_column_number_density
  CH4:     COPERNICUS/S5P/OFFL/L3_CH4  → CH4_column_volume_mixing_ratio_dry_air
  Aerosol: COPERNICUS/S5P/OFFL/L3_AER_AI → absorbing_aerosol_index
Res:      3.5x5.5km | Daily 2018-present
```

---

## 9. OCEAN AND COASTAL

### Sea Surface Temperature (GHRSST/JAXA)
```
GEE ID:   JAXA/GCOM-C/L3/OCEAN/SST/V3 | Res: 4km | Daily 2018-present
```

### MODIS Aqua Ocean Color (Chlorophyll)
```
GEE ID:   NASA/OCEANDATA/MODIS-Aqua/L3SMI
Bands:    chlor_a (mg/m3) — phytoplankton / eutrophication proxy
```

---

## Dataset Selection Quick Guide

| Task | First Choice | Alternative |
|------|-------------|-------------|
| Current vegetation health | COPERNICUS/S2_SR_HARMONIZED | MODIS MOD13Q1 |
| Long-term vegetation trend (20yr+) | MODIS/061/MOD13Q1 | Landsat 5+7+8+9 |
| Urban growth | LANDSAT/LC08-09 + GHSL | Dynamic World |
| Flood extent (current, cloudy weather) | COPERNICUS/S1_GRD (SAR) | — |
| Historical flood occurrence | JRC/GSW1_4 | DFO events |
| Forest loss / deforestation | Hansen GFC | Dynamic World trees |
| Land cover (current) | Dynamic World | ESA WorldCover |
| Terrain / slope / aspect | COPERNICUS/DEM/GLO30 | NASADEM, SRTM |
| Rainfall / precipitation | UCSB-CHG/CHIRPS/DAILY | ERA5 Land |
| Drought monitoring | TerraClimate PDSI | SMAP soil moisture |
| Fire detection (current) | VIIRS NRT | MODIS fire |
| Fire severity (historical) | Landsat/S2 NBR | — |
| Air quality / pollution | Sentinel-5P TROPOMI | — |
| Urban heat island | MODIS LST + Landsat thermal | — |
| Population exposure | WorldPop | GHSL Population |
| Economic activity proxy | VIIRS Nighttime Lights | — |
