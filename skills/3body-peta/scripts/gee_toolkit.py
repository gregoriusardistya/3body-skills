"""
GEE Toolkit — Reusable helper functions for geemap + Google Earth Engine workflows.

USAGE in skill responses:
    from scripts.gee_toolkit import *
    # Or copy the specific function you need into the user's script

This file bundles the most frequently needed patterns so Claude doesn't
reinvent them in every response. Each function is self-documented.
"""

import ee
import geemap
import pandas as pd


# ==============================================================================
# CLOUD MASKING
# ==============================================================================

def mask_s2_clouds(image):
    """
    Mask clouds and cirrus from Sentinel-2 SR images using the QA60 band.
    Also scales reflectance values from 0–10000 to 0.0–1.0.
    Apply with: .map(mask_s2_clouds) on a Sentinel-2 ImageCollection.
    """
    qa = image.select('QA60')
    cloud_bit_mask = 1 << 10
    cirrus_bit_mask = 1 << 11
    mask = qa.bitwiseAnd(cloud_bit_mask).eq(0).And(
           qa.bitwiseAnd(cirrus_bit_mask).eq(0))
    return image.updateMask(mask) \
               .divide(10000) \
               .copyProperties(image, ['system:time_start', 'system:index'])


def mask_s2_scl(image):
    """
    Higher-quality Sentinel-2 cloud mask using the Scene Classification Layer (SCL).
    Removes: clouds (8,9), cirrus (10), cloud shadows (3), snow (11).
    Better than QA60 for detailed analysis. Also scales to 0.0–1.0.
    """
    scl = image.select('SCL')
    # Keep: 4=vegetation, 5=bare soil, 6=water, 7=unclassified
    mask = scl.neq(3).And(scl.neq(8)).And(scl.neq(9)).And(scl.neq(10)).And(scl.neq(11))
    return image.updateMask(mask) \
               .divide(10000) \
               .copyProperties(image, ['system:time_start', 'system:index'])


def mask_landsat89_clouds(image):
    """
    Mask clouds and cloud shadows from Landsat 8 or 9 Collection 2 Level-2.
    Also scales reflectance (SR_B*) and thermal (ST_B*) bands.
    Apply with: .map(mask_landsat89_clouds) on LANDSAT/LC09/C02/T1_L2 or LC08.
    """
    qa = image.select('QA_PIXEL')
    cloud_mask  = qa.bitwiseAnd(1 << 3).eq(0)   # Cloud
    shadow_mask = qa.bitwiseAnd(1 << 4).eq(0)   # Cloud shadow
    dilated     = qa.bitwiseAnd(1 << 1).eq(0)   # Dilated cloud
    mask = cloud_mask.And(shadow_mask).And(dilated)
    optical  = image.select('SR_B.').multiply(0.0000275).add(-0.2)
    thermal  = image.select('ST_B.*').multiply(0.00341802).add(149.0)
    return image.addBands(optical, None, True) \
               .addBands(thermal, None, True) \
               .updateMask(mask) \
               .copyProperties(image, ['system:time_start', 'system:index'])


def mask_landsat457_clouds(image):
    """
    Cloud masking for Landsat 4, 5, 7 Collection 2 Level-2.
    Note: Landsat 7 has SLC-off striping after May 2003 — warn users.
    """
    qa = image.select('QA_PIXEL')
    mask = qa.bitwiseAnd(1 << 3).eq(0).And(qa.bitwiseAnd(1 << 4).eq(0))
    optical = image.select('SR_B.').multiply(0.0000275).add(-0.2)
    return image.addBands(optical, None, True).updateMask(mask) \
               .copyProperties(image, ['system:time_start', 'system:index'])


def mask_modis_qa(image):
    """
    Mask low-quality pixels from MODIS surface reflectance (MOD09GA, MYD09GA).
    Uses the SummaryQA band: 0=good, 1=marginal, 2=snow/ice, 3=cloudy.
    """
    qa = image.select('SummaryQA')
    return image.updateMask(qa.lte(1))


# ==============================================================================
# SPECTRAL INDICES — all sensors
# ==============================================================================

def compute_indices_s2(image):
    """
    Compute a full suite of spectral indices for Sentinel-2 SR.
    Assumes reflectance is already scaled to 0.0–1.0.
    Returns the image with new bands appended.
    """
    ndvi = image.normalizedDifference(['B8', 'B4']).rename('NDVI')
    ndwi = image.normalizedDifference(['B3', 'B8']).rename('NDWI')       # Open water
    mndwi = image.normalizedDifference(['B3', 'B11']).rename('MNDWI')    # Modified water (urban)
    ndbi = image.normalizedDifference(['B11', 'B8']).rename('NDBI')      # Built-up
    nbr  = image.normalizedDifference(['B8', 'B12']).rename('NBR')       # Burn ratio
    ndre = image.normalizedDifference(['B8A', 'B5']).rename('NDRE')      # Red edge vegetation
    lswi = image.normalizedDifference(['B8', 'B11']).rename('LSWI')      # Leaf water

    evi = image.expression(
        '2.5 * ((NIR - RED) / (NIR + 6 * RED - 7.5 * BLUE + 1))',
        {'NIR': image.select('B8'), 'RED': image.select('B4'), 'BLUE': image.select('B2')}
    ).rename('EVI')

    savi = image.expression(
        '((NIR - RED) / (NIR + RED + 0.5)) * 1.5',
        {'NIR': image.select('B8'), 'RED': image.select('B4')}
    ).rename('SAVI')

    bsi = image.expression(
        '((SWIR1 + RED) - (NIR + BLUE)) / ((SWIR1 + RED) + (NIR + BLUE))',
        {'SWIR1': image.select('B11'), 'RED': image.select('B4'),
         'NIR': image.select('B8'), 'BLUE': image.select('B2')}
    ).rename('BSI')

    return image.addBands([ndvi, ndwi, mndwi, ndbi, nbr, ndre, lswi, evi, savi, bsi])


def compute_indices_landsat(image):
    """
    Compute spectral indices for Landsat 8/9 Collection 2 Level-2.
    Assumes reflectance already scaled to 0.0–1.0 (after mask_landsat89_clouds).
    """
    ndvi  = image.normalizedDifference(['SR_B5', 'SR_B4']).rename('NDVI')
    ndwi  = image.normalizedDifference(['SR_B3', 'SR_B5']).rename('NDWI')
    mndwi = image.normalizedDifference(['SR_B3', 'SR_B6']).rename('MNDWI')
    ndbi  = image.normalizedDifference(['SR_B6', 'SR_B5']).rename('NDBI')
    nbr   = image.normalizedDifference(['SR_B5', 'SR_B7']).rename('NBR')

    evi = image.expression(
        '2.5 * ((NIR - RED) / (NIR + 6 * RED - 7.5 * BLUE + 1))',
        {'NIR': image.select('SR_B5'), 'RED': image.select('SR_B4'), 'BLUE': image.select('SR_B2')}
    ).rename('EVI')

    savi = image.expression(
        '((NIR - RED) / (NIR + RED + 0.5)) * 1.5',
        {'NIR': image.select('SR_B5'), 'RED': image.select('SR_B4')}
    ).rename('SAVI')

    return image.addBands([ndvi, ndwi, mndwi, ndbi, nbr, evi, savi])


# ==============================================================================
# AREA OF INTEREST HELPERS
# ==============================================================================

def aoi_from_place(place_name: str, buffer_m: int = 10000) -> ee.Geometry:
    """
    Get an AOI from a place name (geocoded) with an optional buffer in meters.
    Examples:
        aoi = aoi_from_place('Nairobi, Kenya')
        aoi = aoi_from_place('Punjab, India', buffer_m=50000)
    """
    return geemap.geocode(place_name).geometry().buffer(buffer_m)


def aoi_from_bbox(lon_min, lat_min, lon_max, lat_max) -> ee.Geometry:
    """Create AOI from bounding box coordinates [west, south, east, north]."""
    return ee.Geometry.Rectangle([lon_min, lat_min, lon_max, lat_max])


def aoi_from_geojson(path: str) -> ee.Geometry:
    """Load AOI from a local GeoJSON or shapefile path."""
    return geemap.shp_to_ee(path).geometry() if path.endswith('.shp') \
           else geemap.geojson_to_ee(path).geometry()


def aoi_from_country(country_name: str) -> ee.Geometry:
    """
    Get the full boundary of a country from the Large Scale International Boundary (LSIB) dataset.
    Example: aoi = aoi_from_country('Kenya')
    """
    countries = ee.FeatureCollection('USDOS/LSIB_SIMPLE/2017')
    country = countries.filter(ee.Filter.eq('country_na', country_name))
    return country.geometry()


# ==============================================================================
# COMPOSITE BUILDERS
# ==============================================================================

def s2_seasonal_composite(aoi, year: int, season: str = 'annual',
                           cloud_pct: int = 20, mask_fn=None):
    """
    Build a Sentinel-2 composite for a given year and season.

    season options:
        'annual'  — full year median (Jan–Dec)
        'dry'     — Oct–Mar (Northern Hemisphere) / adjust as needed
        'wet'     — Apr–Sep
        'q1'      — Jan–Mar
        'q2'      — Apr–Jun
        'q3'      — Jul–Sep
        'q4'      — Oct–Dec

    Returns masked, scaled median composite with indices computed.
    """
    season_dates = {
        'annual': (f'{year}-01-01', f'{year}-12-31'),
        'dry':    (f'{year}-10-01', f'{year+1}-03-31'),
        'wet':    (f'{year}-04-01', f'{year}-09-30'),
        'q1':     (f'{year}-01-01', f'{year}-03-31'),
        'q2':     (f'{year}-04-01', f'{year}-06-30'),
        'q3':     (f'{year}-07-01', f'{year}-09-30'),
        'q4':     (f'{year}-10-01', f'{year}-12-31'),
    }
    start, end = season_dates[season]
    mask_fn = mask_fn or mask_s2_clouds
    col = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
        .filterDate(start, end) \
        .filterBounds(aoi) \
        .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', cloud_pct)) \
        .map(mask_fn)
    composite = col.median()
    return compute_indices_s2(composite)


def landsat_annual_composite(aoi, year: int, sensor: str = 'LC09'):
    """
    Build a Landsat 8 or 9 annual composite.
    sensor: 'LC09' (Landsat 9, 2021-present) or 'LC08' (Landsat 8, 2013-present)
    Returns masked, scaled composite with indices.
    """
    col = ee.ImageCollection(f'LANDSAT/{sensor}/C02/T1_L2') \
        .filterDate(f'{year}-01-01', f'{year}-12-31') \
        .filterBounds(aoi) \
        .filter(ee.Filter.lt('CLOUD_COVER', 20)) \
        .map(mask_landsat89_clouds)
    composite = col.median()
    return compute_indices_landsat(composite)


# ==============================================================================
# EXPORT HELPERS
# ==============================================================================

def export_image_local(image, filename: str, aoi, scale: int = 30,
                        crs: str = 'EPSG:4326', band: str = None):
    """
    Export a GEE image to a local GeoTIFF file.
    Wraps geemap.ee_export_image with sensible defaults and progress messages.

    For large areas (>country scale), use export_image_drive() instead.
    """
    img = image.select(band) if band else image
    print(f"Exporting to: {filename}")
    print(f"Resolution: {scale}m | CRS: {crs}")
    print("This may take 1–5 minutes for large areas...")
    geemap.ee_export_image(
        img.toFloat(),
        filename=filename,
        scale=scale,
        crs=crs,
        region=aoi,
        file_per_band=False
    )
    print(f"✅ Export complete: {filename}")


def export_image_drive(image, description: str, folder: str = 'GEE_Exports',
                        aoi=None, scale: int = 30, crs: str = 'EPSG:4326'):
    """
    Submit a GEE batch export to Google Drive (for large areas).
    Returns the task object so status can be monitored.

    After calling, check progress at: https://code.earthengine.google.com/tasks
    """
    task = ee.batch.Export.image.toDrive(
        image=image.toFloat(),
        description=description,
        folder=folder,
        fileNamePrefix=description,
        scale=scale,
        crs=crs,
        region=aoi,
        maxPixels=1e13,
        fileFormat='GeoTIFF'
    )
    task.start()
    print(f"✅ Export task '{description}' submitted to Google Drive folder '{folder}'")
    print(f"   Monitor at: https://code.earthengine.google.com/tasks")
    return task


def export_features_csv(feature_collection, filename: str):
    """Export a GEE FeatureCollection to CSV for use in ArcGIS Pro / Excel."""
    geemap.ee_to_csv(feature_collection, filename=filename)
    print(f"✅ CSV exported: {filename}")


def export_features_shp(feature_collection, filename: str):
    """Export a GEE FeatureCollection to Shapefile for ArcGIS Pro."""
    geemap.ee_to_shp(feature_collection, filename=filename)
    print(f"✅ Shapefile exported: {filename}")


# ==============================================================================
# MAP VISUALIZATION HELPERS
# ==============================================================================

# Standard visualization parameter sets — use directly or customize
VIS_PARAMS = {
    'NDVI': {
        'min': -0.1, 'max': 0.8,
        'palette': ['#d73027', '#fc8d59', '#fee090', '#91cf60', '#1a9850']
    },
    'NDWI': {
        'min': -0.5, 'max': 0.5,
        'palette': ['#d7191c', '#ffffbf', '#2c7bb6']
    },
    'MNDWI': {
        'min': -0.3, 'max': 0.3,
        'palette': ['#ffffcc', '#a1dab4', '#41b6c4', '#2c7fb8', '#253494']
    },
    'NDBI': {
        'min': -0.5, 'max': 0.5,
        'palette': ['#1a9641', '#ffffbf', '#d7191c']
    },
    'NBR': {
        'min': -0.5, 'max': 0.7,
        'palette': ['#d7191c', '#ffffbf', '#1a9641']
    },
    'LST_CELSIUS': {
        'min': 15, 'max': 45,
        'palette': ['#313695', '#4575b4', '#74add1', '#abd9e9',
                    '#fee090', '#fdae61', '#f46d43', '#d73027']
    },
    'RGB_S2': {
        'bands': ['B4', 'B3', 'B2'],
        'min': 0, 'max': 0.3, 'gamma': 1.3
    },
    'RGB_LANDSAT': {
        'bands': ['SR_B4', 'SR_B3', 'SR_B2'],
        'min': 0.02, 'max': 0.35, 'gamma': 1.3
    },
    'FALSE_COLOR_S2': {
        'bands': ['B8', 'B4', 'B3'],   # NIR-Red-Green highlights vegetation
        'min': 0, 'max': 0.5, 'gamma': 1.3
    },
    'SWIR_COMPOSITE_S2': {
        'bands': ['B12', 'B8A', 'B4'],  # Good for geology, burned areas
        'min': 0, 'max': 0.5, 'gamma': 1.3
    },
    'DEM': {
        'min': 0, 'max': 3000,
        'palette': ['#313695', '#4575b4', '#abd9e9', '#fee090',
                    '#fdae61', '#d73027', '#a50026', 'white']
    },
    'DYNAMIC_WORLD': {
        'min': 0, 'max': 8,
        'palette': ['#419BDF', '#397D49', '#88B053', '#7A87C6',
                    '#E49635', '#DFC35A', '#C4281B', '#A59B8F', '#B39FE1']
    }
}


def make_map(center_location, zoom: int = 10, basemap: str = 'HYBRID') -> geemap.Map:
    """
    Create a standard geemap Map with Google Hybrid basemap.
    center_location: place name string OR ee.Geometry OR [lat, lon]
    """
    Map = geemap.Map()
    Map.add_basemap(basemap)
    if isinstance(center_location, str):
        geom = geemap.geocode(center_location).geometry()
        Map.centerObject(geom, zoom)
    elif isinstance(center_location, (ee.Geometry, ee.Feature, ee.FeatureCollection)):
        Map.centerObject(center_location, zoom)
    else:
        Map.set_center(center_location[1], center_location[0], zoom)
    return Map


def add_layer_with_legend(Map, image, vis_params: dict, name: str,
                           legend_title: str = None, opacity: float = 0.8):
    """
    Add a layer to the map and automatically add a matching colorbar.
    """
    Map.addLayer(image, vis_params, name, opacity=opacity)
    if 'palette' in vis_params:
        Map.addColorbar(vis_params, label=legend_title or name, width='200px')
    return Map


# ==============================================================================
# STATISTICS & REPORTING
# ==============================================================================

def image_stats(image, band: str, aoi, scale: int = 30) -> dict:
    """
    Compute descriptive statistics for a single band over an AOI.
    Returns: mean, std, min, max, p25, p75 as Python floats.
    """
    stats = image.select(band).reduceRegion(
        reducer=ee.Reducer.mean()
                .combine(ee.Reducer.stdDev(), '', True)
                .combine(ee.Reducer.minMax(), '', True)
                .combine(ee.Reducer.percentile([25, 75]), '', True),
        geometry=aoi,
        scale=scale,
        maxPixels=1e13,
        bestEffort=True
    ).getInfo()
    return {
        'mean':  round(stats.get(f'{band}_mean', 0), 4),
        'std':   round(stats.get(f'{band}_stdDev', 0), 4),
        'min':   round(stats.get(f'{band}_min', 0), 4),
        'max':   round(stats.get(f'{band}_max', 0), 4),
        'p25':   round(stats.get(f'{band}_p25', 0), 4),
        'p75':   round(stats.get(f'{band}_p75', 0), 4),
    }


def area_by_class(classified_image, aoi, scale: int = 100,
                  class_names: list = None) -> pd.DataFrame:
    """
    Calculate area (km²) for each class in a classified integer image.
    Useful for: Dynamic World, land cover, flood extent, vegetation zones.
    """
    area_image = classified_image.unmask(0).pixelArea().divide(1e6)  # km²

    # Get pixel counts per class
    class_areas = classified_image.unmask(0) \
        .reduceRegion(
            reducer=ee.Reducer.frequencyHistogram(),
            geometry=aoi,
            scale=scale,
            maxPixels=1e13,
            bestEffort=True
        ).get('label' if 'label' in classified_image.bandNames().getInfo() else
              classified_image.bandNames().get(0).getInfo())

    hist = class_areas.getInfo()
    pixel_area_km2 = (scale / 1000) ** 2  # Each pixel in km²

    rows = []
    for class_id, count in sorted(hist.items(), key=lambda x: int(x[0])):
        rows.append({
            'class_id': int(class_id),
            'class_name': class_names[int(class_id)] if class_names else f'Class {class_id}',
            'area_km2': round(count * pixel_area_km2, 2)
        })

    df = pd.DataFrame(rows)
    df['percent'] = (df['area_km2'] / df['area_km2'].sum() * 100).round(1)
    return df


def zonal_stats_by_feature(image, band: str, feature_collection,
                            scale: int = 30, reducer=None) -> pd.DataFrame:
    """
    Compute per-feature statistics — like ArcGIS Pro's Zonal Statistics as Table.
    Returns a DataFrame with one row per feature.
    """
    reducer = reducer or ee.Reducer.mean()
    result = image.select(band).reduceRegions(
        collection=feature_collection,
        reducer=reducer,
        scale=scale
    )
    return geemap.ee_to_df(result)
