"""
ArcGIS Bridge — Integration helpers connecting Google Earth Engine / geemap with ArcGIS Pro.

USAGE:
    Run inside ArcGIS Pro's Python Notebook (Insert → New Notebook)
    or in the ArcGIS Pro Python Window.

    Requires: arcpy (ships with ArcGIS Pro), geemap, earthengine-api
    Install geemap into ArcGIS Pro's Python: pip install geemap --user
"""

import os
import sys
import tempfile
from pathlib import Path

try:
    import arcpy
    ARCPY_AVAILABLE = True
except ImportError:
    ARCPY_AVAILABLE = False   # ArcGIS functions need the ArcGIS Pro Python; no output on import

try:
    import ee
    import geemap
    GEE_AVAILABLE = True
except ImportError:
    GEE_AVAILABLE = False     # initialize_gee() reports how to install geemap


# ==============================================================================
# INITIALIZATION
# ==============================================================================

def initialize_gee(project_id: str = None):
    """
    Initialize Google Earth Engine inside ArcGIS Pro.
    Call this at the top of every ArcGIS Pro notebook before using GEE.

    project_id: Your Google Cloud project ID from console.cloud.google.com
    """
    if not GEE_AVAILABLE:
        raise RuntimeError("geemap not installed. Run: pip install geemap --user")

    if project_id:
        ee.Initialize(project=project_id)
    else:
        ee.Authenticate()
        project = input("Enter your Google Cloud project ID: ")
        ee.Initialize(project=project)
    print("✅ Google Earth Engine connected")
    return True


def get_current_map_extent_as_aoi(buffer_m: int = 0) -> 'ee.Geometry':
    """
    Get the current ArcGIS Pro map extent as a GEE geometry.
    Useful for automatic AOI definition — analyzes whatever the user is looking at.

    buffer_m: Optional buffer in meters around the extent.
    """
    if not ARCPY_AVAILABLE:
        raise RuntimeError("arcpy not available")

    extent = arcpy.env.extent
    if extent is None:
        extent = arcpy.da.SearchCursor  # fallback
        raise ValueError("No map extent set. Open a map and zoom to your area first.")

    coords = [extent.XMin, extent.YMin, extent.XMax, extent.YMax]
    geom = ee.Geometry.Rectangle(coords)
    if buffer_m > 0:
        geom = geom.buffer(buffer_m)
    print(f"✅ AOI set from map extent: {coords}")
    return geom


def get_active_project_path() -> str:
    """Get the ArcGIS Pro project folder for saving outputs."""
    if not ARCPY_AVAILABLE:
        return tempfile.gettempdir()
    aprx = arcpy.mp.ArcGISProject("CURRENT")
    return os.path.dirname(aprx.filePath)


# ==============================================================================
# EXPORT AND ADD TO MAP
# ==============================================================================

def gee_to_arcgis_layer(image, layer_name: str, aoi,
                          scale: int = 30, crs: str = 'EPSG:4326',
                          output_folder: str = None) -> str:
    """
    The core function: export a GEE image and immediately add it to the active ArcGIS Pro map.

    Steps:
    1. Exports GEE image as GeoTIFF to the ArcGIS Pro project folder
    2. Adds it as a raster layer in the current map
    3. Returns the path to the file

    Example:
        gee_to_arcgis_layer(ndvi_image, 'NDVI 2023', aoi, scale=10)
    """
    if not ARCPY_AVAILABLE:
        raise RuntimeError("arcpy not available — run inside ArcGIS Pro")

    output_folder = output_folder or get_active_project_path()
    filename = os.path.join(output_folder, f"{layer_name.replace(' ', '_')}.tif")

    print(f"Exporting '{layer_name}' to: {filename}")
    print(f"Resolution: {scale}m | CRS: {crs}")

    geemap.ee_export_image(
        image.toFloat(),
        filename=filename,
        scale=scale,
        crs=crs,
        region=aoi,
        file_per_band=False
    )

    # Add to current ArcGIS Pro map
    aprx = arcpy.mp.ArcGISProject("CURRENT")
    active_map = aprx.activeMap
    if active_map:
        active_map.addDataFromPath(filename)
        print(f"✅ '{layer_name}' added to ArcGIS Pro map")
    else:
        print(f"✅ File exported. Open ArcGIS Pro and add: {filename}")

    return filename


def gee_vector_to_arcgis(feature_collection, layer_name: str,
                           output_folder: str = None) -> str:
    """
    Export a GEE FeatureCollection as a Shapefile and add it to the ArcGIS Pro map.
    Good for classified zones, administrative boundaries, flood polygons, etc.
    """
    output_folder = output_folder or get_active_project_path()
    filename = os.path.join(output_folder, f"{layer_name.replace(' ', '_')}.shp")

    geemap.ee_to_shp(feature_collection, filename=filename)

    if ARCPY_AVAILABLE:
        aprx = arcpy.mp.ArcGISProject("CURRENT")
        active_map = aprx.activeMap
        if active_map:
            active_map.addDataFromPath(filename)
            print(f"✅ '{layer_name}' (vector) added to ArcGIS Pro map")

    return filename


def gee_stats_to_arcgis_table(feature_collection, table_name: str,
                                output_folder: str = None) -> str:
    """
    Export GEE statistics as CSV and optionally as an ArcGIS table.
    """
    output_folder = output_folder or get_active_project_path()
    csv_path = os.path.join(output_folder, f"{table_name.replace(' ', '_')}.csv")
    geemap.ee_to_csv(feature_collection, filename=csv_path)
    print(f"✅ Statistics exported to: {csv_path}")
    return csv_path


# ==============================================================================
# BATCH PROCESSING
# ==============================================================================

def batch_export_annual_composites(image_fn, years: list, aoi,
                                    scale: int = 30, output_folder: str = None,
                                    add_to_map: bool = True):
    """
    Export annual composites for a list of years and add them all to ArcGIS Pro.

    image_fn: A function that takes a year (int) and returns an ee.Image
    years: List of years, e.g. [2015, 2016, 2017, 2018, 2019, 2020]

    Example:
        def get_ndvi(year):
            return s2_seasonal_composite(aoi, year).select('NDVI')

        batch_export_annual_composites(get_ndvi, range(2018, 2024), aoi, scale=10)
    """
    output_folder = output_folder or get_active_project_path()
    exported_files = []

    for year in years:
        layer_name = f"Year_{year}"
        filename = os.path.join(output_folder, f"{layer_name}.tif")
        print(f"Exporting year {year}...")

        try:
            img = image_fn(year)
            geemap.ee_export_image(
                img.toFloat(),
                filename=filename,
                scale=scale,
                region=aoi,
                file_per_band=False
            )
            exported_files.append(filename)
            print(f"  ✅ {year} complete")
        except Exception as e:
            print(f"  ❌ {year} failed: {e}")

    if add_to_map and ARCPY_AVAILABLE:
        aprx = arcpy.mp.ArcGISProject("CURRENT")
        active_map = aprx.activeMap
        if active_map:
            for fp in exported_files:
                active_map.addDataFromPath(fp)
            print(f"✅ Added {len(exported_files)} layers to ArcGIS Pro map")

    return exported_files


# ==============================================================================
# ARCGIS RASTER PROCESSING (after import)
# ==============================================================================

def apply_colormap_and_save_layout(layer_name: str, colormap_name: str = 'NDVI',
                                    output_pdf: str = None):
    """
    Apply a standard colormap to a raster layer and optionally export a map layout as PDF.

    colormap_name options: 'NDVI', 'Temperature', 'Elevation', 'WaterDepth', 'Urban'
    Requires: ArcGIS Pro 3.x
    """
    if not ARCPY_AVAILABLE:
        raise RuntimeError("arcpy not available")

    colormaps = {
        'NDVI': 'Red to Green',
        'Temperature': 'Heat Map 1',
        'Elevation': 'Elevation #1',
        'WaterDepth': 'Blue Bright',
        'Urban': 'Yellow to Dark Red'
    }

    aprx = arcpy.mp.ArcGISProject("CURRENT")
    active_map = aprx.activeMap

    for lyr in active_map.listLayers(layer_name):
        sym = lyr.symbology
        if hasattr(sym, 'colorizer'):
            sym.colorizer.stretchType = 'PercentClip'
            sym.colorizer.minPercent = 2.0
            sym.colorizer.maxPercent = 2.0
            sym.colorizer.colorRamp = aprx.listColorRamps(colormaps.get(colormap_name, 'Red to Green'))[0]
            lyr.symbology = sym
            print(f"✅ Colormap '{colormap_name}' applied to '{layer_name}'")

    if output_pdf and aprx.listLayouts():
        layout = aprx.listLayouts()[0]
        layout.exportToPDF(output_pdf, resolution=300)
        print(f"✅ Map exported to PDF: {output_pdf}")


def reclassify_raster(input_raster: str, output_raster: str,
                       remap_table: list):
    """
    Reclassify a raster (e.g., NDVI → vegetation classes).
    Wraps arcpy.sa.Reclassify.

    remap_table: List of [min, max, new_value] tuples
    Example for NDVI:
        remap_table = [
            (-1.0, 0.0,  1),   # Water/bare
            (0.0,  0.2,  2),   # Sparse veg
            (0.2,  0.4,  3),   # Moderate veg
            (0.4,  0.6,  4),   # Healthy crops
            (0.6,  1.0,  5),   # Dense forest
        ]
    """
    if not ARCPY_AVAILABLE:
        raise RuntimeError("arcpy not available")

    arcpy.CheckOutExtension("Spatial")
    from arcpy.sa import Reclassify, RemapRange

    remap = RemapRange([[r[0], r[1], r[2]] for r in remap_table])
    reclass = Reclassify(input_raster, 'Value', remap, 'NODATA')
    reclass.save(output_raster)
    print(f"✅ Reclassified raster saved: {output_raster}")
    return output_raster


def calculate_area_statistics(raster_path: str, class_field: str = 'Value') -> 'pd.DataFrame':
    """
    Calculate area (km²) per class in a classified raster using arcpy.
    Returns a pandas DataFrame for reporting.
    """
    if not ARCPY_AVAILABLE:
        raise RuntimeError("arcpy not available")

    import pandas as pd

    arcpy.CheckOutExtension("Spatial")

    # Convert raster to polygon, then calculate area
    temp_poly = os.path.join(arcpy.env.workspace or tempfile.gettempdir(), 'temp_poly.shp')
    arcpy.conversion.RasterToPolygon(raster_path, temp_poly, 'NO_SIMPLIFY', class_field)

    rows = []
    with arcpy.da.SearchCursor(temp_poly, [class_field, 'SHAPE@AREA']) as cursor:
        for row in cursor:
            rows.append({'class': row[0], 'area_m2': row[1]})

    arcpy.Delete_management(temp_poly)

    df = pd.DataFrame(rows)
    df = df.groupby('class')['area_m2'].sum().reset_index()
    df['area_km2'] = (df['area_m2'] / 1e6).round(3)
    df = df.drop('area_m2', axis=1)
    return df.sort_values('class')


# ==============================================================================
# FULL PIPELINE EXAMPLES
# ==============================================================================

def run_ndvi_pipeline(project_id: str, location: str, start_date: str,
                       end_date: str, output_folder: str = None):
    """
    Complete NDVI pipeline: GEE → ArcGIS Pro in one function call.

    Example:
        run_ndvi_pipeline(
            project_id='my-gee-project',
            location='Punjab, India',
            start_date='2023-06-01',
            end_date='2023-08-31',
            output_folder=r'C:\\Users\\YourName\\Documents\\GEE_Outputs'
        )
    """
    initialize_gee(project_id)

    aoi = geemap.geocode(location).geometry().buffer(10000)

    s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
        .filterDate(start_date, end_date) \
        .filterBounds(aoi) \
        .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20))

    def mask(img):
        qa = img.select('QA60')
        mask = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
        return img.updateMask(mask).divide(10000)

    composite = s2.map(mask).median()
    ndvi = composite.normalizedDifference(['B8', 'B4']).rename('NDVI')

    output_folder = output_folder or get_active_project_path()
    return gee_to_arcgis_layer(ndvi, f'NDVI_{location}_{start_date[:4]}', aoi,
                                scale=10, output_folder=output_folder)
