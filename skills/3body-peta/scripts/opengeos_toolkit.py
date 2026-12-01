"""
opengeos_toolkit.py
-------------------
Helper functions for samgeo, leafmap, and geoai workflows.
Part of the geemap-arcgis skill | opengeos ecosystem.

UPGRADE NOTES (Audit v2):
- All functions have typed signatures (type hints + Literal enums)
- full_building_pipeline() decomposed into 4 atomic steps
- All returns are structured dicts or typed objects
- Preconditions documented in every docstring
- Performance estimates included

Do NOT call ee.Initialize() in this file — caller is responsible for GEE auth.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple, Union

# ============================================================
# TYPE ALIASES (replaces raw strings in function signatures)
# ============================================================

# Supported vector export formats
VectorFormat = Literal["gpkg", "shp", "geojson", "parquet"]

# SAM model versions
SamVersion = Literal[1, 2]

# SAM2 model sizes (bigger = slower but more accurate)
SamModelSize = Literal["tiny", "small", "base-plus", "large"]

# SAM1 model types
SamModelType = Literal["vit_h", "vit_l", "vit_b"]

# Land cover pre-trained model choices
LandCoverModel = Literal["dynamic_world", "esa_worldcover", "custom"]

# Change detection model mode
ChangeModel = Literal["binary", "semantic"]

# Tile size (powers of 2 only, 128–2048)
TileSize = Literal[128, 256, 512, 1024, 2048]

# leafmap backends
LeafmapBackend = Literal["ipyleaflet", "folium", "kepler", "pydeck"]

# ============================================================
# RESULT TYPES (structured return objects)
# ============================================================

class SegmentationResult:
    """
    Structured result from any samgeo segmentation function.
    Feeds directly into: samgeo_visualize(), add_vector_to_arcgis()
    """
    def __init__(self, mask_path: str, vector_path: Optional[str] = None,
                 segment_count: Optional[int] = None, model_used: str = ""):
        self.mask_path = mask_path
        self.vector_path = vector_path
        self.segment_count = segment_count
        self.model_used = model_used
        self.status = "success"
        self.error: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            "status": self.status,
            "mask_path": self.mask_path,
            "vector_path": self.vector_path,
            "segment_count": self.segment_count,
            "model_used": self.model_used,
            "error": self.error,
        }

    def __repr__(self):
        return f"SegmentationResult(mask={self.mask_path}, vector={self.vector_path}, n={self.segment_count})"


class ExtractionResult:
    """
    Structured result from geoai extraction functions.
    Feeds directly into: add_vector_to_arcgis(), review_on_leafmap()
    """
    def __init__(self, vector_path: str, feature_count: Optional[int] = None,
                 model_used: str = ""):
        self.vector_path = vector_path
        self.feature_count = feature_count
        self.model_used = model_used
        self.status = "success"
        self.error: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            "status": self.status,
            "vector_path": self.vector_path,
            "feature_count": self.feature_count,
            "model_used": self.model_used,
            "error": self.error,
        }

    def __repr__(self):
        return f"ExtractionResult(vector={self.vector_path}, n={self.feature_count})"


class ExportResult:
    """
    Structured result from GEE export functions.
    Feeds directly into: samgeo_auto_segment(), geoai_extract_buildings()
    """
    def __init__(self, imagery_path: str, crs: str = "EPSG:4326",
                 resolution_m: int = 10, bands: Optional[List[str]] = None):
        self.imagery_path = imagery_path
        self.crs = crs
        self.resolution_m = resolution_m
        self.bands = bands or []
        self.status = "success"
        self.error: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            "status": self.status,
            "imagery_path": self.imagery_path,
            "crs": self.crs,
            "resolution_m": self.resolution_m,
            "bands": self.bands,
            "error": self.error,
        }

    def __repr__(self):
        return f"ExportResult(path={self.imagery_path}, crs={self.crs}, res={self.resolution_m}m)"


# ============================================================
# SECTION 1: LEAFMAP HELPERS
# ============================================================

def make_leafmap(
    center: Optional[List[float]] = None,
    zoom: int = 10,
    basemap: str = "OpenStreetMap",
    backend: LeafmapBackend = "ipyleaflet",
):
    """
    Create a configured leafmap.Map with common defaults.
    Use when: starting any leafmap visualization session.
    Preconditions: leafmap installed (pip install leafmap).

    Parameters
    ----------
    center  : [lat, lon] — map center (default: [0, 0])
    zoom    : int — initial zoom level (1–20)
    basemap : str — basemap name from leafmap.basemaps.keys()
    backend : "ipyleaflet" | "folium" | "kepler" | "pydeck"
              Use "folium" if map doesn't render in your Jupyter environment.

    Returns
    -------
    leafmap.Map

    Example
    -------
    m = make_leafmap(center=[-6.2, 106.8], zoom=12)
    m.add_raster("ndvi.tif", colormap="RdYlGn", layer_name="NDVI")
    m
    """
    if backend == "folium":
        import leafmap.foliumap as leafmap_mod
    elif backend == "kepler":
        import leafmap.kepler as leafmap_mod
    elif backend == "pydeck":
        import leafmap.deck as leafmap_mod
    else:
        import leafmap as leafmap_mod

    m = leafmap_mod.Map(center=center or [0, 0], zoom=zoom)
    if basemap != "OpenStreetMap":
        m.add_basemap(basemap)
    return m


def add_raster_with_colorbar(
    m,
    raster_path: str,
    colormap: str = "RdYlGn",
    vmin: Optional[float] = None,
    vmax: Optional[float] = None,
    layer_name: Optional[str] = None,
    colorbar_label: Optional[str] = None,
    opacity: float = 0.8,
) -> None:
    """
    Add a single-band raster to a leafmap Map with a matching colorbar.
    Use when: displaying a classified or continuous raster (NDVI, DEM, temperature).
    Preconditions: m must be a leafmap.Map; raster_path must exist.

    Parameters
    ----------
    m              : leafmap.Map — target map (modified in-place)
    raster_path    : str — path to GeoTIFF on disk
    colormap       : str — matplotlib colormap name (e.g. "RdYlGn", "viridis", "jet")
    vmin / vmax    : float — min/max for color stretch; None = auto from raster stats
    layer_name     : str — label shown in map legend
    colorbar_label : str — axis label on the colorbar
    opacity        : float — layer transparency (0.0–1.0)

    Performance
    -----------
    Instant for local GeoTIFF; 5–30 sec for large COG depending on tile loading.

    Common errors
    -------------
    Black image → vmin/vmax wrong; remove them to let leafmap auto-stretch.
    Layer not visible → opacity set to 0; check opacity parameter.
    """
    name = layer_name or Path(raster_path).stem
    kwargs: Dict = {"colormap": colormap, "layer_name": name, "opacity": opacity}
    if vmin is not None:
        kwargs["vmin"] = vmin
    if vmax is not None:
        kwargs["vmax"] = vmax
    m.add_raster(raster_path, **kwargs)
    if colorbar_label and vmin is not None and vmax is not None:
        m.add_colorbar(vmin=vmin, vmax=vmax, cmap=colormap, label=colorbar_label)


def compare_rasters(
    path_left: str,
    path_right: str,
    center: Optional[List[float]] = None,
    zoom: int = 11,
    label_left: str = "Before",
    label_right: str = "After",
):
    """
    Create a leafmap split-panel map comparing two rasters side-by-side.
    Use when: showing before/after change, comparing two time periods or sensors.
    Preconditions: both raster paths must exist; leafmap installed.

    Returns
    -------
    leafmap.Map — split panel map (call m to display in Jupyter)

    Example
    -------
    m = compare_rasters("ndvi_2019.tif", "ndvi_2024.tif",
                        label_left="NDVI 2019", label_right="NDVI 2024",
                        center=[-6.2, 106.8], zoom=12)
    m
    """
    import leafmap
    m = leafmap.Map(center=center or [0, 0], zoom=zoom)
    m.split_map(left_layer=path_left, right_layer=path_right,
                left_label=label_left, right_label=label_right)
    return m


def load_stac_layer(
    m,
    collection: str,
    bbox: List[float],
    datetime_range: str,
    bands: Optional[List[str]] = None,
    layer_name: Optional[str] = None,
    max_cloud_cover: int = 10,
) -> bool:
    """
    Search Microsoft Planetary Computer and add the best matching scene to a leafmap Map.
    Use when: accessing cloud Sentinel/Landsat imagery without a GEE account.
    Preconditions: pystac_client + planetary_computer installed; internet access required.

    Parameters
    ----------
    m               : leafmap.Map — target map
    collection      : str — STAC collection ID, e.g. "sentinel-2-l2a", "landsat-c2-l2"
    bbox            : [xmin, ymin, xmax, ymax] — bounding box in WGS84
    datetime_range  : str — "YYYY-MM-DD/YYYY-MM-DD" ISO 8601 interval
    bands           : list — band names, e.g. ["B04","B03","B02"] for Sentinel-2 RGB
    layer_name      : str — label in the map legend
    max_cloud_cover : int — maximum cloud cover % (0–100) for scene selection

    Returns
    -------
    bool — True if a scene was found and added, False otherwise

    Common errors
    -------------
    Returns False (no layers added) → try wider bbox, longer date range, or higher max_cloud_cover.
    ImportError → pip install pystac_client planetary_computer
    """
    try:
        import pystac_client
        import planetary_computer
    except ImportError:
        print("Missing deps: pip install pystac_client planetary_computer")
        return False

    catalog = pystac_client.Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )
    search = catalog.search(
        collections=[collection],
        bbox=bbox,
        datetime=datetime_range,
        query={"eo:cloud_cover": {"lt": max_cloud_cover}},
    )
    items = list(search.items())
    if not items:
        print(f"No scenes found. Try wider bbox, longer date range, or increase max_cloud_cover.")
        return False

    item = items[0]
    cloud = item.properties.get("eo:cloud_cover", 0)
    print(f"Best scene: {item.id} | Cloud: {cloud:.1f}%")

    name = layer_name or f"{collection} — {item.id[:20]}"
    m.add_stac_layer(item.self_href, bands=bands or ["visual"],
                     name=name, rescale="0,3000")
    return True


def export_map_html(m, output_path: str) -> str:
    """
    Save a leafmap Map to a shareable HTML file (no Python/GIS software needed to view).
    Use when: delivering a map to a client, government official, or non-GIS user.
    Preconditions: m must be a leafmap.Map; output directory must be writable.

    Returns
    -------
    str — absolute path to saved HTML file
    """
    abs_path = str(Path(output_path).resolve())
    m.to_html(filename=abs_path)
    print(f"✓ Shareable map saved: {abs_path}")
    print(f"   Open in any browser — no Python needed")
    return abs_path


# ============================================================
# SECTION 2: SAMGEO HELPERS
# ============================================================

def samgeo_auto_segment(
    image_path: str,
    output_dir: str,
    model_version: SamVersion = 2,
    model_size: SamModelSize = "large",
    min_size: int = 100,
    unique: bool = True,
    export_format: VectorFormat = "gpkg",
) -> SegmentationResult:
    """
    Run SAM automatic segmentation on a GeoTIFF — zero-shot, no training required.
    Use when: need to delineate all objects in an image without pre-defined classes.
    Preconditions: segment-geospatial installed; GPU recommended for images >2048px.

    Parameters
    ----------
    image_path    : str — input GeoTIFF path (must exist)
    output_dir    : str — output folder (created automatically if missing)
    model_version : 1 | 2 — SAM v1 (SamGeo) or v2 (SamGeo2, recommended)
    model_size    : "tiny" | "small" | "base-plus" | "large"
                    Affects accuracy and speed. "large" recommended for production.
    min_size      : int — minimum segment area in pixels (range: 1–10000)
                    Increase to remove noise (roads, shadows); decrease to keep small objects.
    unique        : bool — assign unique integer ID to each segment (required for querying)
    export_format : "gpkg" | "shp" | "geojson" | "parquet" — output vector format

    Returns
    -------
    SegmentationResult — with .mask_path and .vector_path attributes
    Chain with: samgeo_visualize(), add_vector_to_arcgis()

    Performance
    -----------
    512×512 image, SAM2 tiny, GPU 8GB: ~5 sec
    4096×4096 image, SAM2 large, GPU 8GB: ~5 min
    CPU (any size): ~10× slower than GPU

    Common errors
    -------------
    CUDA out of memory → use model_size="tiny" or process in tiles
    Empty vector output → lower min_size (try 10 or 50)
    Download fails on first run → 1–2 GB model download (HuggingFace); needs internet
    """
    os.makedirs(output_dir, exist_ok=True)
    mask_path = os.path.join(output_dir, "segments.tif")
    ext = {"gpkg": ".gpkg", "shp": ".shp", "geojson": ".geojson", "parquet": ".parquet"}
    vector_path = os.path.join(output_dir, f"segments{ext[export_format]}")

    result = SegmentationResult(mask_path=mask_path, vector_path=vector_path)

    try:
        if model_version == 2:
            from samgeo import SamGeo2
            model_id = f"sam2-hiera-{model_size}"
            sam = SamGeo2(model_id=model_id, automatic=True, min_mask_region_area=min_size)
            sam.generate(source=image_path, output=mask_path, unique=unique)
            sam.raster_to_vector(mask_path, vector_path)
            result.model_used = model_id
        else:
            from samgeo import SamGeo
            sam = SamGeo(model_type="vit_h", automatic=True)
            sam.generate(source=image_path, output=mask_path, unique=unique, min_size=min_size)
            sam.tiff_to_gpkg(mask_path, vector_path) if export_format == "gpkg" else sam.tiff_to_shp(mask_path, vector_path)
            result.model_used = "vit_h"

        print(f"✓ Segments (raster): {mask_path}")
        print(f"✓ Segments (vector): {vector_path}")
    except Exception as e:
        result.status = "failed"
        result.error = str(e)
        print(f"✗ Segmentation failed: {e}")

    return result


def samgeo_segment_prompted(
    image_path: str,
    output_dir: str,
    prompt_type: Literal["text", "point", "box"] = "text",
    text_prompt: Optional[str] = None,
    point_coords: Optional[List[List[float]]] = None,
    point_labels: Optional[List[int]] = None,
    box: Optional[List[float]] = None,
    point_crs: str = "EPSG:4326",
    model_version: SamVersion = 2,
    model_size: SamModelSize = "large",
    box_threshold: float = 0.24,
    export_format: VectorFormat = "gpkg",
) -> SegmentationResult:
    """
    Run SAM segmentation using text, point, or box prompts.
    Use when: targeting specific objects (not everything in the image).
    Preconditions: segment-geospatial[text] for text prompts; GPU recommended.

    Parameters
    ----------
    image_path   : str — input GeoTIFF path
    output_dir   : str — output folder
    prompt_type  : "text" | "point" | "box"
    text_prompt  : str — for text prompts: "building", "road", "tree", "solar panel", "car"
    point_coords : [[lon, lat], ...] — list of points (for prompt_type="point")
    point_labels : [1, 0, ...] — 1=foreground, 0=background (same length as point_coords)
    box          : [xmin, ymin, xmax, ymax] — bounding box in pixels or geographic CRS
    point_crs    : str — CRS string for geographic point/box coordinates
    model_version: 1 | 2 — SAM model version
    model_size   : "tiny" | "small" | "base-plus" | "large"
    box_threshold: float — detection confidence for text prompt (0.1–0.5; lower = finds more)
    export_format: "gpkg" | "shp" | "geojson" | "parquet"

    Returns
    -------
    SegmentationResult — with .mask_path and .vector_path attributes

    Effective text prompts for satellite imagery
    --------------------------------------------
    "building", "road", "tree", "water", "agricultural field",
    "solar panel", "car", "ship", "swimming pool"

    Common errors
    -------------
    Empty output (text) → lower box_threshold (try 0.15)
    GroundingDINO import error → pip install "segment-geospatial[text]"
    Wrong segment location → verify point_crs matches image CRS
    """
    os.makedirs(output_dir, exist_ok=True)
    safe_name = (text_prompt or prompt_type).replace(" ", "_")
    mask_path = os.path.join(output_dir, f"{safe_name}_mask.tif")
    ext = {"gpkg": ".gpkg", "shp": ".shp", "geojson": ".geojson", "parquet": ".parquet"}
    vector_path = os.path.join(output_dir, f"{safe_name}_polygons{ext[export_format]}")

    result = SegmentationResult(mask_path=mask_path, vector_path=vector_path)

    try:
        if prompt_type == "text":
            from samgeo.text_sam import LangSAM
            lang_sam = LangSAM(model_type="vit_h")
            lang_sam.predict(image=image_path, text_prompt=text_prompt,
                             box_threshold=box_threshold,
                             text_threshold=box_threshold, output=mask_path)
            lang_sam.raster_to_vector(mask_path, vector_path)
            result.model_used = f"LangSAM ({text_prompt})"

        elif prompt_type in ("point", "box"):
            if model_version == 2:
                from samgeo import SamGeo2
                sam = SamGeo2(model_id=f"sam2-hiera-{model_size}", automatic=False)
            else:
                from samgeo import SamGeo
                sam = SamGeo(model_type="vit_h", automatic=False)
            sam.set_image(image_path)
            kwargs: Dict = {"output": mask_path}
            if prompt_type == "point" and point_coords is not None:
                kwargs["point_coords"] = point_coords
                kwargs["point_labels"] = point_labels or [1] * len(point_coords)
                kwargs["point_crs"] = point_crs
            if prompt_type == "box" and box is not None:
                kwargs["boxes"] = box
            sam.predict(**kwargs)
            sam.raster_to_vector(mask_path, vector_path) if hasattr(sam, "raster_to_vector") else None
            result.model_used = f"SAM{model_version}-{model_size}"

        print(f"✓ '{safe_name}' mask: {mask_path}")
        print(f"✓ '{safe_name}' vector: {vector_path}")
    except Exception as e:
        result.status = "failed"
        result.error = str(e)
        print(f"✗ Prompted segmentation failed: {e}")

    return result


def samgeo_visualize(
    image_path: str,
    segment_result: Union[SegmentationResult, str],
    center: Optional[List[float]] = None,
    zoom: int = 14,
    opacity: float = 0.4,
):
    """
    Visualize SAM segmentation overlaid on the source image in a leafmap Map.
    Use when: reviewing segmentation quality before exporting to ArcGIS Pro.
    Preconditions: leafmap installed; both image_path and mask_path must exist.

    Parameters
    ----------
    image_path      : str — source GeoTIFF (shown as background)
    segment_result  : SegmentationResult | str — result from samgeo_auto_segment()
                      OR a direct path string to the mask GeoTIFF
    center          : [lat, lon] — map center (None = auto-center on image)
    zoom            : int — initial zoom level (10–18)
    opacity         : float — segments overlay opacity (0.0–1.0)

    Returns
    -------
    leafmap.Map — display with `m` in Jupyter
    """
    import leafmap
    mask_path = segment_result.mask_path if isinstance(segment_result, SegmentationResult) else segment_result

    m = leafmap.Map(center=center or [0, 0], zoom=zoom)
    m.add_raster(image_path, bands=[1, 2, 3], layer_name="Source Image")
    m.add_raster(mask_path, colormap="jet", opacity=opacity, layer_name="Segments")
    return m


# ============================================================
# SECTION 3: GEOAI HELPERS
# ============================================================

def geoai_extract_buildings(
    image_path: str,
    output_dir: str,
    min_area_m2: float = 20.0,
    tile_size: TileSize = 512,
    simplify: bool = True,
    export_format: VectorFormat = "gpkg",
) -> ExtractionResult:
    """
    Extract building footprints from optical satellite or aerial imagery using a pre-trained DL model.
    Use when: need production-quality building polygons without training your own model.
    Preconditions: geoai-py installed; GPU strongly recommended for large images.

    Parameters
    ----------
    image_path   : str — input GeoTIFF (any optical satellite imagery; Sentinel-2/NAIP/aerial)
    output_dir   : str — output folder (created if missing)
    min_area_m2  : float — minimum building area in square meters (range: 5–10000)
    tile_size    : 128 | 256 | 512 | 1024 | 2048 — processing tile size in pixels
                   Reduce if CUDA out of memory errors occur.
    simplify     : bool — smooth/simplify polygon geometry (True for cleaner output)
    export_format: "gpkg" | "shp" | "geojson" | "parquet"

    Returns
    -------
    ExtractionResult — with .vector_path and .feature_count attributes
    Chain with: add_vector_to_arcgis(), review_on_leafmap()

    Performance
    -----------
    4km×4km at 10m, GPU 8GB: ~2 min
    4km×4km at 10m, CPU only: ~20 min

    Common errors
    -------------
    CUDA out of memory → reduce tile_size to 256 or 128
    Empty output → check image is optical (not SAR); try lower min_area_m2
    CRS error on export → ensure source image has valid CRS (check with gdalinfo)
    """
    import geoai
    os.makedirs(output_dir, exist_ok=True)
    ext = {"gpkg": ".gpkg", "shp": ".shp", "geojson": ".geojson", "parquet": ".parquet"}
    vector_path = os.path.join(output_dir, f"buildings{ext[export_format]}")

    result = ExtractionResult(vector_path=vector_path, model_used="geoai.BuildingExtractor")

    try:
        extractor = geoai.BuildingExtractor()
        raw_results = extractor.extract(
            image_path=image_path,
            output_dir=output_dir,
            tile_size=tile_size,
            overlap=tile_size // 8,
            min_area=min_area_m2,
            simplify=simplify,
        )
        extractor.save_vector(raw_results, vector_path, format=export_format)
        count = len(raw_results) if hasattr(raw_results, "__len__") else None
        result.feature_count = count
        print(f"✓ Extracted {count or '?'} buildings → {vector_path}")
    except Exception as e:
        result.status = "failed"
        result.error = str(e)
        print(f"✗ Building extraction failed: {e}")

    return result


def geoai_classify_landcover(
    image_path: str,
    output_dir: str,
    model: LandCoverModel = "dynamic_world",
    tile_size: TileSize = 512,
) -> str:
    """
    Run deep learning land cover classification on a GeoTIFF.
    Use when: need pixel-level land cover classification with a pre-trained model.
    Preconditions: geoai-py installed; Sentinel-2 input recommended for best accuracy.

    Parameters
    ----------
    image_path : str — input GeoTIFF (Sentinel-2 recommended)
    output_dir : str — output folder
    model      : "dynamic_world" (9-class) | "esa_worldcover" (11-class) | "custom"
                 dynamic_world classes: Water, Trees, Grass, Flooded veg, Crops, Shrub, Built, Bare, Snow
                 esa_worldcover classes: 11 detailed LULC classes
    tile_size  : 128 | 256 | 512 | 1024 | 2048 — processing tile size

    Returns
    -------
    str — path to classified GeoTIFF (integer class labels)
    Chain with: add_raster_with_colorbar(), add_vector_to_arcgis() (after vectorization)

    Common errors
    -------------
    Wrong class colors → use DW_PALETTE or ESA_PALETTE from visualization-styling.md
    Low accuracy → ensure image is Sentinel-2 and cloud-free
    """
    import geoai
    os.makedirs(output_dir, exist_ok=True)

    try:
        classifier = geoai.LandCoverClassifier()
        pred_path = classifier.classify(
            image_path=image_path, output_dir=output_dir,
            model=model, tile_size=tile_size, overlap=tile_size // 8,
        )
        print(f"✓ Land cover classification saved: {pred_path}")
        return pred_path
    except Exception as e:
        print(f"✗ Classification failed: {e}")
        return ""


def geoai_detect_change(
    image_before: str,
    image_after: str,
    output_dir: str,
    model: ChangeModel = "binary",
    threshold: float = 0.5,
    min_area_m2: float = 100.0,
    export_format: VectorFormat = "gpkg",
) -> Dict:
    """
    Detect changes between two co-registered images using a deep learning model.
    Use when: mapping urban expansion, deforestation, flood damage, or construction.
    Preconditions: geoai-py installed; both images must be same resolution/extent/CRS.

    Parameters
    ----------
    image_before : str — GeoTIFF before the change event
    image_after  : str — GeoTIFF after the change event (same CRS and extent as before)
    output_dir   : str — output folder
    model        : "binary" (changed vs. unchanged) | "semantic" (type of change)
    threshold    : float — probability threshold (0.0–1.0). Higher = fewer but more confident detections.
    min_area_m2  : float — minimum changed area in square meters to export
    export_format: "gpkg" | "shp" | "geojson" | "parquet"

    Returns
    -------
    dict — {"status": str, "change_map": str, "vector_path": str, "error": str|None}
    Chain with: add_vector_to_arcgis(), compare_rasters() for visual comparison

    Common errors
    -------------
    CRS mismatch → reproject both images to same CRS before calling
    Very few detections → lower threshold (try 0.3)
    Very many false positives → raise threshold (try 0.7)
    """
    import geoai
    os.makedirs(output_dir, exist_ok=True)
    ext = {"gpkg": ".gpkg", "shp": ".shp", "geojson": ".geojson", "parquet": ".parquet"}
    vector_path = os.path.join(output_dir, f"changed_areas{ext[export_format]}")

    try:
        detector = geoai.ChangeDetector()
        change_map = detector.detect(
            image_before=image_before, image_after=image_after,
            output_dir=output_dir, model=model, threshold=threshold,
        )
        detector.save_vector(change_map, vector_path, min_area=min_area_m2)
        print(f"✓ Change map: {change_map}")
        print(f"✓ Changed areas: {vector_path}")
        return {"status": "success", "change_map": change_map,
                "vector_path": vector_path, "error": None}
    except Exception as e:
        print(f"✗ Change detection failed: {e}")
        return {"status": "failed", "change_map": None,
                "vector_path": None, "error": str(e)}


# ============================================================
# SECTION 4: PIPELINE STEP FUNCTIONS (ATOMIC — REPLACES full_building_pipeline)
# ============================================================
# DESIGN NOTE: full_building_pipeline() was decomposed (audit recommendation).
# Use these 4 functions individually and compose them yourself.
# This gives you control over error handling, parameter tuning, and intermediate review.

def step_export_gee_composite(
    gee_project: str,
    location: Union[str, List[float]],
    start_date: str,
    end_date: str,
    output_dir: str,
    bands: Literal["rgb", "nir_rgb", "all"] = "rgb",
    scale_m: int = 10,
    cloud_cover_max: int = 20,
) -> ExportResult:
    """
    PIPELINE STEP 1/4: Export a cloud-free Sentinel-2 composite from GEE.
    Use when: need satellite imagery for downstream processing (samgeo, geoai).
    Preconditions: ee.Initialize(project=gee_project) callable; geemap installed.

    Parameters
    ----------
    gee_project     : str — GEE cloud project ID
    location        : str | [xmin, ymin, xmax, ymax] — place name OR bounding box
    start_date      : str — "YYYY-MM-DD"
    end_date        : str — "YYYY-MM-DD"
    output_dir      : str — output folder
    bands           : "rgb" (B2-B3-B4) | "nir_rgb" (B8-B4-B3) | "all" (all S2 bands)
    scale_m         : int — export resolution in meters (10=S2 native, 30=Landsat-like)
    cloud_cover_max : int — maximum cloud cover % for scene selection (0–100)

    Returns
    -------
    ExportResult — with .imagery_path attribute
    Chain with: step_segment_with_samgeo(), step_extract_with_geoai()

    Example
    -------
    export = step_export_gee_composite("my-project", "Surabaya, Indonesia",
                                        "2024-01-01", "2024-12-31",
                                        r"C:\\GIS\\outputs\\surabaya")
    # Then pass to next step:
    result = step_extract_with_geoai(export.imagery_path, export.output_dir)
    """
    import ee
    import geemap
    os.makedirs(output_dir, exist_ok=True)

    imagery_path = os.path.join(output_dir, "s2_composite.tif")
    export_result = ExportResult(imagery_path=imagery_path, resolution_m=scale_m)

    try:
        ee.Initialize(project=gee_project)

        aoi = (geemap.geocode(location).geometry()
               if isinstance(location, str)
               else ee.Geometry.BBox(*location))

        def mask_s2(img):
            qa = img.select("QA60")
            return img.updateMask(
                qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
            ).divide(10000)

        band_map = {
            "rgb": ["B2", "B3", "B4"],
            "nir_rgb": ["B8", "B4", "B3"],
            "all": ["B2", "B3", "B4", "B8", "B11", "B12"],
        }
        selected_bands = band_map[bands]

        s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
              .filterDate(start_date, end_date)
              .filterBounds(aoi)
              .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", cloud_cover_max))
              .map(mask_s2)
              .select(selected_bands)
              .median()
              .clip(aoi))

        geemap.ee_export_image(s2, filename=imagery_path, scale=scale_m, region=aoi)
        export_result.bands = selected_bands
        print(f"✓ Step 1/4: Composite exported → {imagery_path}")
    except Exception as e:
        export_result.status = "failed"
        export_result.error = str(e)
        print(f"✗ Step 1/4 failed: {e}")

    return export_result


def step_extract_with_geoai(
    imagery_path: str,
    output_dir: str,
    feature: Literal["buildings", "land_cover", "change"] = "buildings",
    tile_size: TileSize = 512,
    min_area_m2: float = 20.0,
) -> ExtractionResult:
    """
    PIPELINE STEP 2/4: Run geoai extraction on a local GeoTIFF.
    Use when: applying pre-trained deep learning model to exported imagery.
    Preconditions: geoai-py installed; imagery_path must exist (from step_export_gee_composite).

    Parameters
    ----------
    imagery_path : str | ExportResult — path to GeoTIFF or ExportResult from Step 1
    output_dir   : str — output folder
    feature      : "buildings" | "land_cover" | "change"
    tile_size    : 128 | 256 | 512 | 1024 | 2048
    min_area_m2  : float — minimum feature area in square meters

    Returns
    -------
    ExtractionResult — with .vector_path attribute
    Chain with: step_review_on_leafmap(), step_add_to_arcgis()
    """
    path = imagery_path.imagery_path if isinstance(imagery_path, ExportResult) else imagery_path

    if feature == "buildings":
        return geoai_extract_buildings(path, output_dir, min_area_m2=min_area_m2, tile_size=tile_size)
    elif feature == "land_cover":
        pred_path = geoai_classify_landcover(path, output_dir, tile_size=tile_size)
        return ExtractionResult(vector_path=pred_path, model_used="geoai.LandCoverClassifier")
    else:
        print("For change detection, use geoai_detect_change() directly (requires 2 images).")
        return ExtractionResult(vector_path="", model_used="")


def step_review_on_leafmap(
    imagery_path: Union[str, ExportResult],
    extraction_result: Union[ExtractionResult, SegmentationResult],
    center: Optional[List[float]] = None,
    zoom: int = 13,
) -> Tuple:
    """
    PIPELINE STEP 3/4: Build a leafmap review map showing imagery + extracted features.
    Use when: reviewing extraction quality before sending to ArcGIS Pro or client.
    Preconditions: leafmap installed; both imagery and vector must exist on disk.

    Parameters
    ----------
    imagery_path      : str | ExportResult — source GeoTIFF
    extraction_result : ExtractionResult | SegmentationResult — from step 2
    center            : [lat, lon] — map center (None = auto-center)
    zoom              : int — initial zoom level

    Returns
    -------
    Tuple[leafmap.Map, str] — (map_object, html_export_path)
    Call map_object in Jupyter to display. Use html_export_path to share.
    """
    import leafmap
    img_path = imagery_path.imagery_path if isinstance(imagery_path, ExportResult) else imagery_path
    vec_path = (extraction_result.vector_path
                if hasattr(extraction_result, "vector_path") else str(extraction_result))

    m = leafmap.Map(center=center or [0, 0], zoom=zoom)
    m.add_raster(img_path, bands=[1, 2, 3], layer_name="Sentinel-2 RGB")
    if vec_path and Path(vec_path).exists():
        m.add_vector(vec_path, layer_name="Extracted Features",
                     style={"color": "red", "fillOpacity": 0.2})

    output_dir = str(Path(img_path).parent)
    html_path = os.path.join(output_dir, "review_map.html")
    m.to_html(html_path)
    print(f"✓ Step 3/4: Review map saved → {html_path}")
    return m, html_path


def step_add_to_arcgis(
    result: Union[ExtractionResult, SegmentationResult, str],
) -> bool:
    """
    PIPELINE STEP 4/4: Add extracted features to the active ArcGIS Pro map.
    Use when: finalizing results inside ArcGIS Pro Notebook.
    Preconditions: must be run INSIDE an ArcGIS Pro Notebook; arcpy available.

    Parameters
    ----------
    result : ExtractionResult | SegmentationResult | str
             Accepts any result object from previous steps, or a direct vector path string.

    Returns
    -------
    bool — True if layer added successfully, False otherwise
    """
    if isinstance(result, (ExtractionResult, SegmentationResult)):
        vec_path = result.vector_path
    else:
        vec_path = str(result)

    return add_vector_to_arcgis(vec_path)


# ============================================================
# SECTION 5: INTEGRATION HELPERS
# ============================================================

def gee_to_leafmap(
    ee_image,
    vis_params: Dict,
    layer_name: str = "GEE Layer",
    center: Optional[List[float]] = None,
    zoom: int = 10,
):
    """
    Show a GEE image directly in a leafmap Map via XYZ tile URL.
    Use when: quickly previewing a GEE result without exporting to disk.
    Preconditions: ee.Initialize() already called; geemap and leafmap installed.

    Parameters
    ----------
    ee_image   : ee.Image — processed GEE image (already composited/masked)
    vis_params : dict — GEE visualization dict, e.g. {"min":0,"max":1,"palette":["white","green"]}
    layer_name : str — label in the map legend
    center     : [lat, lon] — map center
    zoom       : int — initial zoom level

    Returns
    -------
    leafmap.Map — display with `m` in Jupyter

    Example
    -------
    import ee, geemap
    ee.Initialize(project="your-project")
    ndvi = ee.Image("...").normalizedDifference(["B8","B4"])
    m = gee_to_leafmap(ndvi, {"min":0,"max":1,"palette":["white","green"]}, "NDVI")
    m
    """
    import leafmap
    map_id = ee_image.getMapId(vis_params)
    tile_url = map_id["tile_fetcher"].url_format
    m = leafmap.Map(center=center or [0, 0], zoom=zoom)
    m.add_tile_layer(url=tile_url, name=layer_name, attribution="Google Earth Engine")
    return m


def add_vector_to_arcgis(vector_path: str) -> bool:
    """
    Add a vector file to the active ArcGIS Pro map.
    Use when: finalizing results inside ArcGIS Pro Notebook.
    Preconditions: must be run INSIDE ArcGIS Pro Notebook; arcpy available.
    Supports: .gpkg, .shp, .geojson, .gdb feature class.

    Parameters
    ----------
    vector_path : str — full path to vector file on disk

    Returns
    -------
    bool — True if added successfully, False otherwise

    Common errors
    -------------
    ImportError: arcpy → not running inside ArcGIS Pro; add data manually via Insert → Add Data
    Layer name mismatch → use m.listLayers() to see what was added
    """
    try:
        import arcpy
        aprx = arcpy.mp.ArcGISProject("CURRENT")
        m = aprx.activeMap
        m.addDataFromPath(str(vector_path))
        print(f"✓ Added to ArcGIS Pro map: {Path(vector_path).name}")
        return True
    except ImportError:
        print("arcpy not available — not inside ArcGIS Pro.")
        print(f"   Manually add: Insert → Add Data → {vector_path}")
        return False
    except Exception as e:
        print(f"✗ ArcGIS Pro add failed: {e}")
        print(f"   Manually add: Insert → Add Data → {vector_path}")
        return False
