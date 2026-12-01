# leafmap — Interactive Geospatial Mapping Without GEE
# by opengeos | github.com/opengeos/leafmap | leafmap.org

## What is leafmap?

leafmap is a spin-off of geemap built for users who don't have or need Google Earth Engine.
It provides interactive mapping, raster/vector data loading, STAC cloud data access,
WhiteboxTools geoprocessing (500+ tools), and time series visualization — all in Jupyter,
with minimal code. Works with local files, cloud data, web services, and remote sensing imagery.

**Use leafmap when:**
- You have local GeoTIFFs, shapefiles, or GeoJSON to visualize
- You need to access Microsoft Planetary Computer, AWS Open Data, or STAC
- You want WhiteboxTools geoprocessing without a separate GUI
- You don't have/need a GEE account
- You want to build a shareable web map (Streamlit, Voila, Solara)

**Use geemap instead when:**
- You need Google Earth Engine's petabyte satellite archive
- You need server-side cloud masking and compositing at planetary scale

**Package name**: `leafmap`
**Import name**: `import leafmap`
**Documentation**: leafmap.org
**Citation**: Wu (2021), JOSS, DOI: 10.21105/joss.03414

---

## Installation

```bash
pip install leafmap

# With optional backends
pip install leafmap keplergl pydeck     # kepler.gl + pydeck backends
pip install leafmap[all]                # All backends

# Conda
conda install -c conda-forge leafmap

# ArcGIS Pro cloned environment
pip install leafmap --break-system-packages
```

---

## Mapping Backends

leafmap supports 6 rendering backends. Switch by import:

```python
import leafmap                          # Default: ipyleaflet (richest interactivity)
import leafmap.foliumap as leafmap      # Folium (static renders, works in non-Jupyter)
import leafmap.kepler as leafmap        # Kepler.gl (3D, large point clouds)
import leafmap.deck as leafmap          # pydeck (deck.gl, WebGL)
import leafmap.bokehmap as leafmap      # Bokeh (Bokeh-based)
import leafmap.plotlymap as leafmap     # Plotly (Plotly express)
```

> Use the default `import leafmap` for most work. Switch to `foliumap` if the map
> doesn't render properly in your environment.

---

## Core Map Creation

```python
import leafmap

# Basic map
m = leafmap.Map()
m

# Centered map with zoom
m = leafmap.Map(center=[-6.2, 106.8], zoom=10)    # [lat, lon]

# Minimal map (no toolbar, no attribution)
m = leafmap.Map(draw_ctrl=False, measure_ctrl=False,
                attribution_ctrl=False, toolbar_ctrl=False)

# Dark basemap
m = leafmap.Map()
m.add_basemap("CartoDB.DarkMatter")

# All available basemaps
print(leafmap.basemaps.keys())
```

---

## Adding Local Data

### Raster (GeoTIFF)
```python
import leafmap

m = leafmap.Map()

# Single-band raster (NDVI, DEM, classified)
m.add_raster(
    r"C:\GIS\outputs\ndvi.tif",
    colormap="RdYlGn",          # matplotlib colormap name
    vmin=-0.2, vmax=0.8,
    layer_name="NDVI",
    opacity=0.8
)

# RGB raster (3-band GeoTIFF from GEE export)
m.add_raster(
    r"C:\GIS\outputs\rgb_composite.tif",
    bands=[1, 2, 3],            # Band indices (1-based)
    layer_name="True Color"
)

# Multi-band with false color
m.add_raster(
    r"C:\GIS\outputs\multiband_stack.tif",
    bands=[4, 1, 2],            # NIR-R-G false color (bands: NIR=4, Red=1, Green=2)
    layer_name="False Color"
)

m
```

### Vector (Shapefile / GeoJSON / GeoPackage)
```python
# Shapefile
m.add_shp(r"C:\GIS\data\buildings.shp", layer_name="Buildings",
          style={"color": "red", "fillOpacity": 0.3})

# GeoJSON
m.add_geojson(r"C:\GIS\data\flood_extent.geojson", layer_name="Flood Extent",
              style={"color": "blue", "fillOpacity": 0.4})

# GeoPackage
m.add_vector(r"C:\GIS\data\land_use.gpkg", layer_name="Land Use")

# From URL (any accessible URL)
m.add_geojson(
    "https://raw.githubusercontent.com/opengeos/leafmap/master/examples/data/cable_geo.geojson",
    layer_name="Remote GeoJSON"
)
```

### CSV with coordinates
```python
# CSV file with lat/lon columns
m.add_points_from_xy(
    r"C:\GIS\data\monitoring_stations.csv",
    x="longitude",     # Column name for longitude
    y="latitude",      # Column name for latitude
    popup=["station_name", "value"],    # Columns to show on click
    layer_name="Monitoring Stations"
)
```

---

## Cloud-Optimized GeoTIFF (COG) and STAC

Access massive cloud datasets without downloading:

```python
import leafmap

m = leafmap.Map()

# Cloud-Optimized GeoTIFF from any URL
cog_url = "https://opendata.digitalglobe.com/events/california-fire-2020/pre-event/2018-02-16/pine-gulch-fire20/1030010076004E00.tif"
m.add_cog_layer(cog_url, name="COG Image")

# COG with custom visualization
m.add_cog_layer(cog_url, name="COG Image",
                colormap_name="viridis", rescale="0,255")
```

### Microsoft Planetary Computer (STAC)
```python
import leafmap
import pystac_client
import planetary_computer

# Search Planetary Computer catalog
catalog = pystac_client.Client.open(
    "https://planetarycomputer.microsoft.com/api/stac/v1",
    modifier=planetary_computer.sign_inplace,
)

search = catalog.search(
    collections=["sentinel-2-l2a"],
    bbox=[106.0, -7.5, 107.5, -6.0],      # [xmin, ymin, xmax, ymax]
    datetime="2024-06-01/2024-09-30",
    query={"eo:cloud_cover": {"lt": 10}},
)

items = list(search.items())
print(f"Found {len(items)} scenes")

# Add to map directly
m = leafmap.Map()
m.add_stac_layer(
    items[0].self_href,
    bands=["B04", "B03", "B02"],           # True color
    name="Sentinel-2 True Color",
    rescale="0,3000"
)
m
```

### AWS Earth on AWS
```python
# Landsat Collection 2 from AWS
stac_url = "https://landsatonaws.com/stac/catalog.json"
# Use pystac_client to search as above
```

---

## WhiteboxTools — 500+ Geoprocessing Tools

```python
import leafmap
from leafmap import whiteboxtools as wbt

# Available tools (search by keyword)
tools = leafmap.get_whitebox_tools()
wbt_tools = [t for t in tools if "hydro" in t.lower()]
print(wbt_tools[:10])

# Common workflows

# 1. Hillshade from DEM
wbt.hillshade(
    dem=r"C:\GIS\data\dem.tif",
    output=r"C:\GIS\outputs\hillshade.tif",
    azimuth=315.0,
    altitude=30.0
)

# 2. Slope
wbt.slope(
    dem=r"C:\GIS\data\dem.tif",
    output=r"C:\GIS\outputs\slope.tif",
    units="degrees"
)

# 3. Watershed delineation
wbt.breach_depressions(
    dem=r"C:\GIS\data\dem.tif",
    output=r"C:\GIS\outputs\dem_breached.tif"
)
wbt.d8_pointer(
    dem=r"C:\GIS\outputs\dem_breached.tif",
    output=r"C:\GIS\outputs\flow_direction.tif"
)
wbt.watershed(
    d8_pntr=r"C:\GIS\outputs\flow_direction.tif",
    pour_pts=r"C:\GIS\data\pour_points.shp",
    output=r"C:\GIS\outputs\watershed.tif"
)

# 4. Contour lines from DEM
wbt.contours_from_raster(
    input=r"C:\GIS\data\dem.tif",
    output=r"C:\GIS\outputs\contours.shp",
    interval=10.0    # 10-meter contour interval
)

# 5. Buffer analysis
wbt.buffer_raster(
    input=r"C:\GIS\data\roads.tif",
    output=r"C:\GIS\outputs\road_buffer.tif",
    size=100.0    # 100-meter buffer
)
```

---

## Split Map (Before/After Comparison)

```python
import leafmap

m = leafmap.Map(center=[-6.2, 106.8], zoom=12)

# Compare two rasters side-by-side
m.split_map(
    left_layer=r"C:\GIS\data\ndvi_2015.tif",
    right_layer=r"C:\GIS\data\ndvi_2024.tif",
    left_label="NDVI 2015",
    right_label="NDVI 2024"
)
m

# Compare basemaps (no local files needed)
m2 = leafmap.Map(center=[-6.2, 106.8], zoom=12)
m2.split_map(
    left_layer="TERRAIN",
    right_layer="Esri.WorldImagery"
)
m2
```

---

## Choropleth Maps (Statistical Data)

```python
import leafmap
import geopandas as gpd

# Load vector data with attribute to map
gdf = gpd.read_file(r"C:\GIS\data\districts_population.shp")

m = leafmap.Map()
m.add_data(
    gdf,
    column="population_density",      # Attribute column to visualize
    cmap="YlOrRd",                     # Colormap
    legend_title="Population Density (per km²)",
    layer_name="Population"
)
m
```

---

## Heatmaps and Point Density

```python
import leafmap
import pandas as pd

df = pd.read_csv(r"C:\GIS\data\incidents.csv")

m = leafmap.Map()
m.add_heatmap(
    df,
    latitude="lat",
    longitude="lon",
    value="intensity",          # Optional weight column
    name="Incident Heatmap",
    radius=20
)
m
```

---

## Time Series Animation

```python
import leafmap

# From a list of raster files (one per time step)
rasters = [
    r"C:\GIS\data\ndvi_2019.tif",
    r"C:\GIS\data\ndvi_2020.tif",
    r"C:\GIS\data\ndvi_2021.tif",
    r"C:\GIS\data\ndvi_2022.tif",
    r"C:\GIS\data\ndvi_2023.tif",
]

# Note: requires adding layers with timestamps; use leafmap timelapse for COG sequences
# OR use geemap.download_ee_timelapse() for GEE-based animation (see workflows.md)
```

---

## Export and Save

```python
import leafmap

m = leafmap.Map(center=[-6.2, 106.8], zoom=12)
m.add_raster(r"C:\GIS\outputs\ndvi.tif", colormap="RdYlGn", layer_name="NDVI")

# Export interactive map as HTML (shareable without Python)
m.to_html(filename=r"C:\GIS\outputs\ndvi_map.html")

# Save current map view as PNG
m.to_image(filename=r"C:\GIS\outputs\ndvi_map.png")

# Export drawn features (from draw tool) to shapefile
m.save_draw_features(r"C:\GIS\outputs\drawn_features.shp")
```

---

## Integration with geemap and GEE

leafmap and geemap share the same API style. You can combine them:

```python
import ee
import geemap
import leafmap

# 1. Process in GEE → export to disk
ee.Initialize(project="your-project-id")
aoi = geemap.geocode("Bandung, Indonesia").geometry()
ndvi = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterDate("2024-01-01", "2024-12-31").filterBounds(aoi)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
        .median().normalizedDifference(["B8", "B4"]).rename("NDVI").clip(aoi))
geemap.ee_export_image(ndvi, filename=r"C:\GIS\outputs\ndvi.tif",
                        scale=10, region=aoi)

# 2. Visualize the exported result in leafmap
m = leafmap.Map()
m.add_raster(r"C:\GIS\outputs\ndvi.tif",
             colormap="RdYlGn", vmin=-0.2, vmax=0.8, layer_name="NDVI")
m.to_html(r"C:\GIS\outputs\ndvi_map.html")    # Shareable HTML
m
```

---

## ArcGIS Pro Integration

leafmap exports to formats that open directly in ArcGIS Pro:

```python
# GeoTIFF → Add Data in ArcGIS Pro
m.add_raster(...)                        # Visualize in leafmap
# The source GeoTIFF is already ArcGIS Pro compatible

# HTML map → embed in ArcGIS StoryMaps or Dashboard
m.to_html(r"C:\GIS\outputs\map.html")    # Open in browser or embed

# Vector data → directly open in ArcGIS Pro
# GeoJSON, Shapefile, GeoPackage all work natively in ArcGIS Pro 3.x
```

---

## Error Recovery

| Error | Cause | Fix |
|-------|-------|-----|
| `Map() shows blank` | Widget not enabled in Jupyter | `jupyter nbextension enable --py widgetsnbextension` |
| `COG layer fails` | Missing rio-cogeo | `pip install rio-cogeo` |
| `WhiteboxTools not found` | WBT not installed | `pip install whitebox` then `wbt.download()` |
| `STAC search returns 0` | Wrong bbox or date format | Ensure bbox is `[xmin, ymin, xmax, ymax]`, dates `YYYY-MM-DD/YYYY-MM-DD` |
| `add_raster() black image` | Wrong vmin/vmax | Remove vmin/vmax to let leafmap auto-stretch |
| `foliumap` not rendering | ipyleaflet issue | Switch to `import leafmap.foliumap as leafmap` |
