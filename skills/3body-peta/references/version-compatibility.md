# geemap Version Compatibility Guide
# geemap 0.26.x → 0.28.0+ Migration Reference

## Quick Version Check

```python
import geemap
print(geemap.__version__)   # Check installed version
# pip install -U geemap     # Upgrade to latest
```

---

## Version Matrix

| geemap | Python | earthengine-api | ipyleaflet | Key Change |
|--------|--------|-----------------|------------|------------|
| 0.26.x | 3.8–3.11 | ≥0.1.374 | ≥0.18.0 | Stable baseline |
| 0.27.x | 3.8–3.11 | ≥0.1.374 | ≥0.18.0 | Map method refactor |
| 0.28.0 | 3.9–3.12 | ≥0.1.380 | ≥0.18.2 | `geemap.Map()` keyword changes |
| 0.28.x+ | 3.9–3.12 | ≥0.1.384 | ≥0.18.2 | Toolbar & toolbar_ctrl removed |

> **ArcGIS Pro 3.3 ships Python 3.11** — geemap 0.28.x is compatible.

---

## Breaking Changes by Version

### 0.26.x → 0.27.x

#### 1. `add_layer()` → `addLayer()` alias unification
Both names now work, but `addLayer()` is preferred (matches JS Code Editor).

```python
# 0.26.x (still works in 0.27+)
Map.add_layer(ndvi, vis_params, "NDVI")

# 0.27.x preferred
Map.addLayer(ndvi, vis_params, "NDVI")
```

#### 2. `ee_export_image()` parameter rename
`region` parameter now requires an explicit `ee.Geometry`, raw dict no longer silently accepted.

```python
# 0.26.x — worked with raw dict bbox
geemap.ee_export_image(image, filename="out.tif",
                       region={"type": "Polygon", "coordinates": [...]})

# 0.27.x+ — must be ee.Geometry
aoi = ee.Geometry.BBox(lon_min, lat_min, lon_max, lat_max)
geemap.ee_export_image(image, filename="out.tif", region=aoi)
```

#### 3. `Map.to_html()` signature change
`outfile` parameter renamed to `filename`.

```python
# 0.26.x
Map.to_html(outfile="map.html")

# 0.27.x+
Map.to_html(filename="map.html")
```

---

### 0.27.x → 0.28.x

#### 1. `Map()` constructor — `ee_initialize` default changed
In 0.28.0+, `Map()` no longer auto-calls `ee.Initialize()`. You must initialize manually.

```python
# 0.27.x — this worked silently
Map = geemap.Map()

# 0.28.x+ — REQUIRED: initialize first
import ee
ee.Initialize(project="your-project-id")
Map = geemap.Map()
```

**Impact**: Most common cause of `EEException: Not signed in` after upgrading.

#### 2. `toolbar_ctrl` and `toolbar` parameters removed

```python
# 0.27.x — worked
Map = geemap.Map(toolbar_ctrl=True, draw_ctrl=True)

# 0.28.x+ — toolbar_ctrl removed, use draw_ctrl only
Map = geemap.Map(draw_ctrl=True)
```

#### 3. `Map.add_colorbar()` — `colors` renamed to `palette`

```python
# 0.27.x
Map.add_colorbar(colors=["white", "green"], vmin=0, vmax=1, label="NDVI")

# 0.28.x+
Map.add_colorbar(palette=["white", "green"], vmin=0, vmax=1, label="NDVI")
```

#### 4. `geemap.download_ee_video()` → `geemap.download_ee_timelapse()`

```python
# 0.27.x
geemap.download_ee_video(collection, vis_params, out_gif="out.gif",
                         region=aoi, frames_per_second=5)

# 0.28.x+
geemap.download_ee_timelapse(collection, out_gif="out.gif",
                              region=aoi, vis_params=vis_params, fps=5)
```

#### 5. `cartoee` import path change

```python
# 0.26–0.27.x
from geemap import cartoee

# 0.28.x+
import geemap.cartoee as cartoee
# OR
from geemap.cartoee import get_map, add_colorbar, add_north_arrow
```

---

### 0.28.0 → 0.28.x (minor patches)

#### `add_legend()` — `builtin_legend` renamed to `legend_type`

```python
# 0.28.0
Map.add_legend(builtin_legend="NLCD")

# 0.28.2+
Map.add_legend(legend_type="NLCD")
```

#### `Map.set_center()` persists — `Map.setCenter()` deprecated

```python
# Still works but deprecated
Map.setCenter(lon, lat, zoom)

# Preferred
Map.set_center(lon, lat, zoom)
```

---

## Stable API (No Breaking Changes Across 0.26–0.28)

These APIs have been stable — safe to use in any version:

```python
# GEE initialization
ee.Initialize(project="your-project-id")

# Core export functions (use ee.Geometry for region)
geemap.ee_export_image(image, filename, scale, region, crs)
geemap.ee_export_image_to_drive(image, description, folder, scale, region)
geemap.ee_to_csv(fc, filename)
geemap.ee_to_shp(fc, filename)
geemap.ee_to_geojson(fc, filename)

# Map creation
Map = geemap.Map()
Map.centerObject(geometry, zoom)
Map.addLayer(image, vis_params, name, shown, opacity)

# Geometry helpers
geemap.shp_to_ee(shp_path)
geemap.geojson_to_ee(geojson_path)

# Earth Engine standard methods
ee.Image, ee.ImageCollection, ee.FeatureCollection
.filterDate(), .filterBounds(), .select(), .map(), .mosaic()
.normalizedDifference(), .rename(), .clip()
.reduceRegion(), .reduceRegions()
```

---

## Version-Safe Code Template

Write once, works on 0.26.x through 0.28.x+:

```python
# ============================================================
# VERSION-SAFE geemap TEMPLATE
# Tested: geemap 0.26.x, 0.27.x, 0.28.x
# ============================================================
import ee
import geemap
from packaging import version

# --- Step 1: Always initialize explicitly ---
ee.Initialize(project="your-gee-project-id")  # CHANGE THIS

# --- Step 2: Create map safely ---
Map = geemap.Map(center=[0, 0], zoom=3)

# --- Step 3: Version-aware colorbar ---
GEEMAP_VERSION = version.parse(geemap.__version__)

def add_colorbar_safe(Map, palette, vmin, vmax, label):
    """Works on geemap 0.26–0.28+"""
    if GEEMAP_VERSION >= version.parse("0.28.0"):
        Map.add_colorbar(palette=palette, vmin=vmin, vmax=vmax, label=label)
    else:
        Map.add_colorbar(colors=palette, vmin=vmin, vmax=vmax, label=label)

# --- Step 4: Version-aware cartoee import ---
try:
    import geemap.cartoee as cartoee    # 0.28.x+
except ImportError:
    from geemap import cartoee          # 0.26–0.27.x

# --- Step 5: Export (region must be ee.Geometry) ---
aoi = ee.Geometry.BBox(106.0, -7.5, 107.5, -6.0)   # CHANGE THIS

def export_safe(image, filename, scale=30):
    """Safe export for all versions"""
    geemap.ee_export_image(
        image,
        filename=filename,
        scale=scale,
        region=aoi,
        file_per_band=False
    )

print(f"geemap {geemap.__version__} ready")
```

---

## ArcGIS Pro Version Pinning

ArcGIS Pro uses a cloned Python environment. Pin versions to avoid silent breakage:

```bash
# In ArcGIS Pro Python Command Prompt (Run as Administrator)
# After cloning the default arcgispro-py3 environment:

# RECOMMENDED — pin to tested compatible versions
pip install "geemap==0.28.4" \
            "earthengine-api==0.1.384" \
            "ipyleaflet==0.18.2" \
            --break-system-packages
```

**Version combinations known to work in ArcGIS Pro 3.3:**

| ArcGIS Pro | geemap | earthengine-api | Python |
|-----------|--------|-----------------|--------|
| 3.3 | 0.28.4 | 0.1.384 | 3.11 |
| 3.3 | 0.27.2 | 0.1.374 | 3.11 |
| 3.2 | 0.26.4 | 0.1.370 | 3.9 |
| 3.1 | 0.26.2 | 0.1.360 | 3.9 |

---

## earthengine-api Breaking Changes (affects all geemap versions)

### Authentication method change (api ≥ 0.1.370)
`ee.ServiceAccountCredentials` path changed:

```python
# Old (pre 0.1.370)
credentials = ee.ServiceAccountCredentials(service_account, key_file)
ee.Initialize(credentials)

# New (0.1.370+)
credentials = ee.ServiceAccountCredentials(email=service_account,
                                            key_file=key_file)
ee.Initialize(credentials=credentials, project="your-project-id")
```

### Project ID now required (api ≥ 0.1.374)
Without `project=`, you get a deprecation warning; in future versions it will error.

```python
# Will warn in 0.1.374, error in future
ee.Initialize()

# Correct
ee.Initialize(project="your-cloud-project-id")
```

### `ee.data.getAsset()` vs `ee.data.getInfo()` (api ≥ 0.1.380)

```python
# Old
info = ee.data.getInfo("projects/your-project/assets/my_table")

# New (0.1.380+)
info = ee.data.getAsset("projects/your-project/assets/my_table")
```

---

## Deprecation Timeline

| Feature | Deprecated | Removed | Migration |
|---------|-----------|---------|-----------|
| `ee_initialize` in Map() | 0.27.0 | 0.28.0 | Call `ee.Initialize()` manually |
| `toolbar_ctrl` param | 0.27.2 | 0.28.0 | Remove the param |
| `add_colorbar(colors=)` | 0.28.0 | TBD | Use `palette=` |
| `download_ee_video()` | 0.27.0 | 0.28.2 | Use `download_ee_timelapse()` |
| `Map.setCenter()` | 0.28.0 | TBD | Use `Map.set_center()` |
| `Map.to_html(outfile=)` | 0.27.0 | TBD | Use `filename=` |
| `builtin_legend=` | 0.28.0 | TBD | Use `legend_type=` |
| `ee.ServiceAccountCredentials(key_file)` (positional) | api 0.1.370 | api 0.1.380 | Use keyword args |

---

## How to Debug Version Errors

```python
# Run this block first when something breaks after upgrading
import ee, geemap, ipyleaflet, pkg_resources

print("=== Environment Diagnostic ===")
print(f"geemap:           {geemap.__version__}")
print(f"earthengine-api:  {pkg_resources.get_distribution('earthengine-api').version}")
print(f"ipyleaflet:       {ipyleaflet.__version__}")
print(f"Python:           {__import__('sys').version}")

# Test GEE auth
try:
    ee.Initialize(project="your-project-id")
    print("GEE auth:         OK")
    info = ee.String("hello").getInfo()
    print(f"GEE compute:      OK ({info})")
except Exception as e:
    print(f"GEE error:        {e}")
```

---

## Upgrade Path

```bash
# Safe upgrade sequence (do in order):
pip install -U earthengine-api      # 1. API first
pip install -U geemap               # 2. geemap second
pip install -U ipyleaflet           # 3. widgets third

# Verify
python -c "import geemap; print(geemap.__version__)"
python -c "import ee; ee.Initialize(project='your-project'); print(ee.String('ok').getInfo())"
```
