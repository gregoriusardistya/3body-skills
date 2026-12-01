# Visualization and Styling Guide

Everything about making geemap maps look great and exporting them in the right format for ArcGIS Pro, reports, and presentations.

---

## Color Palettes — Standard Sets

Always use these exact palettes for consistency and interpretability.

### NDVI (Red-Yellow-Green)
```python
VIS_NDVI = {
    'min': -0.1, 'max': 0.8,
    'palette': ['#d73027', '#fc8d59', '#fee090', '#91cf60', '#1a9850']
}
# Red = bare/stressed | Yellow = sparse | Green = healthy vegetation
```

### NDWI / MNDWI (Water)
```python
VIS_NDWI = {
    'min': -0.3, 'max': 0.3,
    'palette': ['#d7191c', '#ffffbf', '#2c7bb6']
}
# Red = dry | White = neutral | Blue = water
```

### Elevation (DEM)
```python
VIS_DEM = {
    'min': 0, 'max': 3000,
    'palette': ['#313695', '#4575b4', '#abd9e9', '#fee090', '#fdae61', '#d73027', '#a50026', 'white']
}
# Blue-sea = low | Green = lowland | Yellow = mid | Red = high | White = peak
```

### Land Surface Temperature (Celsius)
```python
VIS_LST = {
    'min': 15, 'max': 45,
    'palette': ['#313695', '#4575b4', '#74add1', '#abd9e9',
                '#fee090', '#fdae61', '#f46d43', '#d73027']
}
# Blue = cool | Orange = warm | Red = hot
```

### False Color (NIR-Red-Green) — highlights vegetation in red
```python
VIS_FALSE_COLOR_S2 = {'bands': ['B8', 'B4', 'B3'], 'min': 0, 'max': 0.5, 'gamma': 1.3}
# Bright red = healthy vegetation | Pink = sparse veg | Cyan = water | White = urban
```

### SWIR Composite (B12-B8A-B4) — geology, fire scars, moisture
```python
VIS_SWIR = {'bands': ['B12', 'B8A', 'B4'], 'min': 0, 'max': 0.5, 'gamma': 1.3}
# Green = vegetation | Magenta = burned/bare | Blue = water | Orange = urban
```

### RGB True Color
```python
VIS_RGB_S2       = {'bands': ['B4', 'B3', 'B2'], 'min': 0.02, 'max': 0.25, 'gamma': 1.4}
VIS_RGB_LANDSAT  = {'bands': ['SR_B4', 'SR_B3', 'SR_B2'], 'min': 0.02, 'max': 0.35, 'gamma': 1.3}
```

### Dynamic World Land Cover (official colors)
```python
VIS_DW = {
    'min': 0, 'max': 8,
    'palette': ['#419BDF',  # 0 Water
                '#397D49',  # 1 Trees
                '#88B053',  # 2 Grass
                '#7A87C6',  # 3 Flooded vegetation
                '#E49635',  # 4 Crops
                '#DFC35A',  # 5 Shrub & scrub
                '#C4281B',  # 6 Built area
                '#A59B8F',  # 7 Bare ground
                '#B39FE1']  # 8 Snow & Ice
}
```

### Classified Change (3-class: loss / no change / gain)
```python
VIS_CHANGE = {
    'min': -1, 'max': 1,
    'palette': ['#d73027', '#ffffbf', '#1a9641']
}
```

### Fire / Burn Severity (NBR dNBR scale)
```python
VIS_BURN_SEVERITY = {
    'min': -0.1, 'max': 1.3,
    'palette': ['#7a8737', '#acbe4d', '#0ae042', '#fff70b',
                '#ffaf38', '#ff641b', '#a41fd6']
}
# Names: Enhanced regrowth | Unburned | Low | Moderate-low | Moderate-high | High | Very high
```

### Rainfall / Precipitation
```python
VIS_RAIN = {
    'min': 0, 'max': 300,   # mm/month
    'palette': ['#f7fbff', '#deebf7', '#c6dbef', '#9ecae1', '#6baed6',
                '#4292c6', '#2171b5', '#08519c', '#08306b']
}
```

---

## Building a Map — Complete Example

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

Map = geemap.Map(center=[0, 30], zoom=4)

# 1. Set basemap
Map.add_basemap('HYBRID')     # Satellite + labels
# Other options: 'ROADMAP', 'TERRAIN', 'SATELLITE', 'OpenStreetMap', 'CartoDB.Positron'

# 2. Add data layers (order matters — last added = top)
Map.addLayer(ndvi, VIS_NDVI, 'NDVI 2023', shown=True, opacity=0.8)
Map.addLayer(aoi, {}, 'Study Area', shown=True, opacity=0.3)

# 3. Add colorbar
Map.addColorbar(
    vis_params=VIS_NDVI,
    label='NDVI — Vegetation Health',
    orientation='horizontal',
    position='bottomright',
    transparent_bg=True,
    layer_name='NDVI'
)

# 4. Add legend (for classified data)
legend_dict = {
    'Water': '#419BDF',
    'Trees': '#397D49',
    'Grass': '#88B053',
    'Built': '#C4281B',
    'Bare':  '#A59B8F'
}
Map.add_legend(title='Land Cover', legend_dict=legend_dict, position='bottomleft')

# 5. Add north arrow, scale bar
Map.add_north_arrow(position='upper_right', scale=0.1)
Map.add_scale_bar(position='lower_left')

# 6. Add text annotation
Map.add_text(text='Data: Sentinel-2 SR | Period: Jan-Dec 2023',
             position='bottomleft', fontsize='11px', background_color='white')

# 7. Add a split map for before/after comparison
Map.split_map(
    left_layer=ndvi_before,
    right_layer=ndvi_after,
    left_vis=VIS_NDVI,
    right_vis=VIS_NDVI
)

Map
```

---

## Exporting Maps as Images

### Static PNG from geemap (Jupyter)
```python
# Take a screenshot of the current map view
Map.to_image(filename='map_output.png', monitor=1)
```

### High-resolution image using cartoee (publication quality)
```python
import geemap.cartoee as cartoee
import matplotlib.pyplot as plt
import cartopy.crs as ccrs

fig = plt.figure(figsize=(10, 8))
ax = cartoee.get_map(ndvi, region=aoi.bounds().getInfo()['coordinates'][0],
                     vis_params=VIS_NDVI)
cartoee.add_colorbar(ax, vis_params=VIS_NDVI, loc='right', label='NDVI')
cartoee.add_north_arrow(ax, text='N', xy=(0.05, 0.25), fontsize=20)
cartoee.add_scale_bar_lite(ax, length=100, xy=(0.1, 0.05), fontsize=14, color='black', unit='km')
ax.set_title('NDVI Analysis — Study Area 2023', fontsize=14, fontweight='bold')
ax.add_feature(cartopy.feature.BORDERS, linestyle='--', alpha=0.5)
plt.tight_layout()
plt.savefig('publication_map.png', dpi=300, bbox_inches='tight')
plt.savefig('publication_map.pdf', dpi=300, bbox_inches='tight')
```

### Animated GIF (time-lapse)
```python
geemap.download_ee_video(
    collection=annual_composites,
    vis_params=VIS_RGB_S2,
    filename='timelapse.gif',
    framesPerSecond=2,
    region=aoi,
    scale=30,
    crs='EPSG:3857'
)
# Add text labels to each frame:
geemap.add_text_to_gif(
    in_gif='timelapse.gif',
    out_gif='timelapse_labeled.gif',
    xy=(10, 10),
    text_sequence=list(range(2010, 2024)),  # Year labels
    font_size=30,
    font_color='white'
)
```

---

## ArcGIS Pro Symbology Guide

### Recommended renderer by output type

**Single-band continuous raster (NDVI, temperature, elevation):**
→ Symbology → Primary Symbology = **Stretch**
→ Stretch type: **Percent Clip** (2% / 2%) or **Standard Deviations** (2n)
→ Color scheme: pick from Color Ramps gallery matching the palette used in GEE

**Integer classified raster (land cover, flood binary):**
→ Symbology → Primary Symbology = **Unique Values**
→ Match class colors to the GEE visualization

**Continuous classified (NDVI in 5 zones, elevation in 10):**
→ Symbology → Primary Symbology = **Classify**
→ Method: Natural Breaks (Jenks) for natural distributions, Equal Interval for even ranges

### Matching GEE hex colors in ArcGIS Pro
1. In Symbology panel, click a color patch
2. Choose "Color Properties"
3. Set Color Model to HEX
4. Paste your hex code (e.g. `#1a9850`)

### Layer blending and transparency
- Transparency slider in Contents panel (right-click layer → Properties → Display)
- Blend modes: Multiply for overlay analysis, Screen for highlight effects
- Use 70–80% opacity when overlaying on satellite basemap

---

## Multi-Layer Map Composition

### Best layer stacking order (bottom to top)
1. Satellite/basemap (bottom)
2. DEM hillshade (Screen blend, 40% opacity)
3. Analysis raster (NDVI, classification) (60–80% opacity)
4. Water bodies (solid blue, 90% opacity)
5. Road/boundary vector (thin lines, 100%)
6. Study area boundary (no fill, colored outline)
7. Labels / annotations (top)

### Synchronized maps for change detection (ArcGIS Pro)
1. Create two maps in the same project
2. View → Link Views → Center and Scale
3. Add "Year 1" layer in left map, "Year 2" in right
4. Turn on split-screen: View → New Horizontal/Vertical Tab Group

---

## Color Accessibility

Use colorblind-safe palettes whenever possible:

```python
# Viridis (colorblind-safe, sequential)
VIS_VIRIDIS = {
    'min': 0, 'max': 1,
    'palette': ['#440154', '#3b528b', '#21918c', '#5ec962', '#fde725']
}

# Plasma (colorblind-safe, sequential, high contrast)
VIS_PLASMA = {
    'min': 0, 'max': 1,
    'palette': ['#0d0887', '#6a00a8', '#b12a90', '#e16462', '#fca636', '#f0f921']
}

# RdYlGn is NOT colorblind-safe (red-green confused by 8% of men)
# Use RdBu or Viridis instead for critical data products
```

### Check palette in geemap
```python
import geemap
# List all built-in palettes
print(dir(geemap.colormaps))

# Use a named palette
palette = geemap.colormaps.get_palette('ndvi', n=256)
```
