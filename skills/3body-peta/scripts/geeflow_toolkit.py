"""
geeflow_toolkit.py — GEEFlow Dataset Generation Wrappers
=========================================================
Practical functions for generating AI training datasets from GEE using GEEFlow.
Run in `geeflow_env` (NOT geemap_env) — requires tensorflow, jax, apache-beam.

GEEFlow: github.com/google-deepmind/geeflow
License: Apache 2.0

Usage:
  conda activate geeflow_env
  python geeflow_toolkit.py
  # or import and call functions from Jupyter
"""

from __future__ import annotations
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="geeflow_toolkit.py", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])

import dataclasses
import functools
import os
import subprocess
from typing import Any, Literal

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Type Aliases
# ---------------------------------------------------------------------------

S2Mode = Literal["L2A", "L1C"]
S1Orbit = Literal["asc", "desc", "both"]
LandsatMode = Literal["T1", "T1_L2", "T2_L2"]
ReduceFn = Literal["median", "mean", "max", "min"]
CloudMaskMethod = Literal["qa60", "cloud_score_plus", "cdi"]
OutputFormat = Literal["tfrecord", "array_record"]


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class DatasetResult:
    """Return type for dataset generation functions."""
    success: bool
    dataset_name: str
    output_dir: str
    split_paths: dict[str, str]   # {"train": "...", "val": "...", "test": "..."}
    error: str | None = None
    n_examples: int | None = None


@dataclasses.dataclass
class StatsResult:
    """Return type for band statistics computation."""
    success: bool
    stats_dir: str
    stats_files: list[str]
    error: str | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _cloud_mask_fn_for(method: CloudMaskMethod):
    """Returns the cloud mask function for the given method string."""
    try:
        from geeflow import ee_data
    except ImportError as e:
        raise ImportError(
            "GEEFlow not installed. Run: pip install -e . in geeflow repo"
        ) from e

    if method == "qa60":
        return ee_data.Sentinel2.im_cloud_mask
    elif method == "cloud_score_plus":
        return ee_data.Sentinel2.im_cloud_score_plus_mask
    elif method == "cdi":
        return ee_data.Sentinel2.im_cloud_mask2
    else:
        raise ValueError(f"Unknown cloud mask method: {method}")


def _get_date_ranges_annual(start_year: int, end_year: int) -> list[tuple]:
    """Returns annual date ranges from start_year to end_year (inclusive)."""
    return [(f"{y}-01-01", 12, 0) for y in range(start_year, end_year + 1)]


def _get_date_ranges_seasonal(year: int, n_quarters: int = 4) -> list[tuple]:
    """Returns quarterly date ranges for a given year."""
    months = [1, 4, 7, 10]
    return [(f"{year}-{m:02d}-01", 3, 0) for m in months[:n_quarters]]


def labels_csv_to_df(
    lat_lon_list: list[tuple[float, float]],
    splits: list[str] | None = None,
    extra_columns: dict[str, list] | None = None,
    output_path: str | None = None,
) -> pd.DataFrame:
    """
    Creates a labels CSV/DataFrame from a list of (lat, lon) coordinates.

    Args:
        lat_lon_list: List of (lat, lon) tuples.
        splits: List of split names ('train', 'val', 'test').
                If None, auto-assigns 70/15/15 split.
        extra_columns: Optional additional columns as dict of {name: values}.
        output_path: If given, saves CSV to this path.

    Returns:
        pd.DataFrame with lat, lon, split columns.

    Example:
        points = [(-6.2088, 106.8456), (-7.25, 112.74), (-8.65, 115.21)]
        df = labels_csv_to_df(points, output_path="C:/GIS/data/labels.csv")
    """
    n = len(lat_lon_list)
    lats, lons = zip(*lat_lon_list)

    if splits is None:
        # Auto 70/15/15 split
        n_train = int(n * 0.70)
        n_val = int(n * 0.15)
        splits = (["train"] * n_train + ["val"] * n_val +
                  ["test"] * (n - n_train - n_val))

    df = pd.DataFrame({"lat": lats, "lon": lons, "split": splits})

    if extra_columns:
        for col, values in extra_columns.items():
            df[col] = values

    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        df.to_csv(output_path, index=False)
        print(f"✓ Labels CSV saved: {output_path} ({len(df)} locations)")

    return df


# ---------------------------------------------------------------------------
# Config builders
# ---------------------------------------------------------------------------

def build_s2_source_config(
    scale: int = 10,
    bands: list[str] | None = None,
    date_ranges: list[tuple] | None = None,
    mode: S2Mode = "L2A",
    max_cloud_pct: int = 50,
    cloud_mask: CloudMaskMethod = "cloud_score_plus",
    reduce_fn: ReduceFn = "median",
):
    """
    Builds a Sentinel-2 source config for GEEFlow.

    Args:
        scale: Pixel resolution in meters (10 = native S2 resolution).
        bands: List of bands to include. Default: B2, B3, B4, B8 (RGB + NIR).
        date_ranges: List of (start_date, num_months, num_days) tuples.
                     Default: single annual 2023 composite.
        mode: "L2A" for surface reflectance (default), "L1C" for TOA.
        max_cloud_pct: Maximum cloud cover per scene (0–100).
        cloud_mask: Cloud masking method.
        reduce_fn: Temporal aggregation function.

    Returns:
        ml_collections.ConfigDict for S2 source.

    Example:
        s2 = build_s2_source_config(
            scale=10,
            bands=["B2", "B3", "B4", "B8"],
            date_ranges=[("2022-01-01", 12, 0), ("2023-01-01", 12, 0)],
        )
    """
    try:
        from geeflow import ee_data, utils
    except ImportError as e:
        raise ImportError("GEEFlow not installed in current environment.") from e

    if bands is None:
        bands = ["B2", "B3", "B4", "B8"]
    if date_ranges is None:
        date_ranges = [("2023-01-01", 12, 0)]

    cfg = utils.get_source_config("Sentinel2", "filter_by_cloud_percentage")
    cfg.scale = scale
    cfg.select = bands
    cfg.kw.mode = mode
    cfg.out_kw.percentage = max_cloud_pct
    cfg.sampling_kw.reduce_fn = reduce_fn
    cfg.sampling_kw.cloud_mask_fn = _cloud_mask_fn_for(cloud_mask)
    cfg.date_ranges = date_ranges
    return cfg


def build_s1_source_config(
    scale: int = 10,
    pols: tuple[str, ...] = ("VV", "VH"),
    orbit: S1Orbit = "both",
    date_ranges: list[tuple] | None = None,
    reduce_fn: ReduceFn = "mean",
):
    """
    Builds a Sentinel-1 SAR source config for GEEFlow.

    Args:
        scale: Pixel resolution in meters (10 = native S1 resolution).
        pols: Polarizations. ("VV", "VH") for most areas.
        orbit: "asc", "desc", or "both". Use "both" unless you have orbit issues.
        date_ranges: Temporal sampling ranges.
        reduce_fn: Temporal aggregation.

    Returns:
        ml_collections.ConfigDict for S1 source.
    """
    try:
        from geeflow import utils
    except ImportError as e:
        raise ImportError("GEEFlow not installed in current environment.") from e

    if date_ranges is None:
        date_ranges = [("2023-01-01", 12, 0)]

    cfg = utils.get_source_config("Sentinel1", "ic")
    cfg.scale = scale
    cfg.kw = {"mode": "IW", "pols": pols, "orbit": orbit}
    cfg.sampling_kw.reduce_fn = reduce_fn
    cfg.date_ranges = date_ranges
    return cfg


def build_dem_source_config(
    dem_type: Literal["NasaDem", "CopDem", "FABDEM"] = "NasaDem",
    scale: int = 30,
    bands: tuple[str, ...] = ("elevation", "slope", "aspect"),
):
    """
    Builds an elevation/terrain source config.

    Args:
        dem_type: DEM product. "NasaDem" is default; "FABDEM" is forest-corrected.
        scale: Pixel resolution (30m = native resolution for all three).
        bands: Terrain bands to include.

    Returns:
        ml_collections.ConfigDict for DEM source.
    """
    try:
        from geeflow import utils
    except ImportError as e:
        raise ImportError("GEEFlow not installed in current environment.") from e

    cfg = utils.get_source_config(dem_type, "im")
    cfg.scale = scale
    cfg.select = bands
    return cfg


def build_hansen_source_config(
    scale: int = 30,
    version: Literal["2022_v1_10", "2024"] = "2022_v1_10",
    bands: list[str] | None = None,
):
    """
    Builds a Hansen Global Forest Change source config.

    Args:
        scale: Pixel resolution in meters.
        version: Dataset version.
        bands: Bands to include. Default: treecover2000, loss, lossyear, gain.

    Returns:
        ml_collections.ConfigDict for Hansen source.
    """
    try:
        from geeflow import utils
    except ImportError as e:
        raise ImportError("GEEFlow not installed in current environment.") from e

    if bands is None:
        bands = ["treecover2000", "loss", "lossyear", "gain"]

    cfg = utils.get_source_config("Hansen", "im")
    cfg.scale = scale
    cfg.kw.mode = version
    cfg.select = bands
    return cfg


def build_dynamic_world_source_config(
    scale: int = 10,
    bands: list[str] | None = None,
    date_ranges: list[tuple] | None = None,
    reduce_fn: ReduceFn = "mean",
):
    """
    Builds a DynamicWorld land cover source config.

    Args:
        scale: Pixel resolution in meters.
        bands: DW class probability bands to include.
               Options: water, trees, grass, flooded_vegetation, crops,
                        shrub_and_scrub, built, bare, snow_and_ice, label, p
        date_ranges: Temporal sampling ranges.
        reduce_fn: Temporal aggregation.

    Returns:
        ml_collections.ConfigDict for DynamicWorld source.
    """
    try:
        from geeflow import utils
    except ImportError as e:
        raise ImportError("GEEFlow not installed in current environment.") from e

    if bands is None:
        bands = ["water", "trees", "crops", "built", "bare"]
    if date_ranges is None:
        date_ranges = [("2023-01-01", 12, 0)]

    cfg = utils.get_source_config("DynamicWorld", "ic")
    cfg.scale = scale
    cfg.select = bands
    cfg.sampling_kw.reduce_fn = reduce_fn
    cfg.date_ranges = date_ranges
    return cfg


# ---------------------------------------------------------------------------
# Full config assemblers
# ---------------------------------------------------------------------------

def build_forest_loss_config(
    labels_path: str,
    output_dir: str,
    img_width_m: int = 480,
    years: list[int] | None = None,
    include_sar: bool = True,
    include_dem: bool = True,
) -> Any:
    """
    Builds a complete GEEFlow config for forest loss / land cover change.

    Sources included: Sentinel-2 (multi-year), optionally Sentinel-1 + NasaDEM.

    Args:
        labels_path: Path to CSV with lat/lon/split columns.
        output_dir: Output directory for TFDS dataset.
        img_width_m: Patch size in meters. 480m = 16×16 pixels at 30m.
        years: List of years for S2 annual composites. Default: [2020, 2022, 2023].
        include_sar: If True, adds Sentinel-1 seasonal composites.
        include_dem: If True, adds NasaDEM terrain.

    Returns:
        ml_collections.ConfigDict ready for export_beam_tfds.

    Example:
        config = build_forest_loss_config(
            labels_path="C:/GIS/data/forest_labels.csv",
            output_dir="C:/GIS/outputs/tfds",
            years=[2020, 2022, 2023],
            include_sar=True,
        )
    """
    try:
        from ml_collections import config_dict as cd
    except ImportError as e:
        raise ImportError("ml_collections not installed.") from e

    if years is None:
        years = [2020, 2022, 2023]

    config = cd.ConfigDict()

    # Labels
    config.labels = cd.ConfigDict()
    config.labels.path = labels_path
    config.labels.img_width_m = img_width_m
    config.labels.max_cell_size_m = 30
    config.labels.meta_keys = ("lat", "lon", "split")

    # Sources
    config.sources = cd.ConfigDict()

    # S2 multi-year
    dr = [(f"{y}-01-01", 12, 0) for y in years]
    config.sources.s2 = build_s2_source_config(
        scale=10,
        bands=["B3", "B4", "B8", "B11"],   # Green, Red, NIR, SWIR1
        date_ranges=dr,
    )

    # Hansen
    config.sources.hansen = build_hansen_source_config(scale=30)

    # Optional S1
    if include_sar:
        config.sources.s1 = build_s1_source_config(
            scale=10,
            date_ranges=[(f"{years[-1]}-01-01", 6, 0),
                         (f"{years[-1]}-07-01", 6, 0)],
        )

    # Optional DEM
    if include_dem:
        config.sources.dem = build_dem_source_config(scale=30)

    return config


def build_urban_change_config(
    labels_path: str,
    img_width_m: int = 320,
    years: list[int] | None = None,
) -> Any:
    """
    Builds a config for urban change / built-up area mapping.

    Sources: Sentinel-2 (multi-year), DynamicWorld, WSF2015, NasaDEM.

    Args:
        labels_path: Path to CSV with lat/lon/split.
        img_width_m: Patch size in meters.
        years: Years for S2 composites. Default: [2018, 2020, 2022, 2023].

    Returns:
        ml_collections.ConfigDict.
    """
    try:
        from geeflow import utils
        from ml_collections import config_dict as cd
    except ImportError as e:
        raise ImportError("GEEFlow not installed.") from e

    if years is None:
        years = [2018, 2020, 2022, 2023]

    config = cd.ConfigDict()

    config.labels = cd.ConfigDict()
    config.labels.path = labels_path
    config.labels.img_width_m = img_width_m
    config.labels.max_cell_size_m = 10
    config.labels.meta_keys = ("lat", "lon", "split")

    config.sources = cd.ConfigDict()

    # S2 multi-year
    dr = [(f"{y}-01-01", 12, 0) for y in years]
    config.sources.s2 = build_s2_source_config(
        scale=10,
        bands=["B3", "B4", "B8", "B11", "B12"],    # Green, Red, NIR, SWIR1, SWIR2
        date_ranges=dr,
    )

    # DynamicWorld
    config.sources.dw = build_dynamic_world_source_config(
        scale=10,
        bands=["built", "crops", "trees", "water"],
        date_ranges=[(f"{years[-1]}-01-01", 12, 0)],
    )

    # WSF2015 built-up
    config.sources.wsf = utils.get_source_config("WSF2015", "im")
    config.sources.wsf.scale = 10

    # DEM
    config.sources.dem = build_dem_source_config(scale=30, bands=("elevation",))

    return config


# ---------------------------------------------------------------------------
# Pipeline runners
# ---------------------------------------------------------------------------

def run_dataset_generation(
    config_path: str,
    dataset_name: str,
    output_dir: str,
    ee_project: str,
    splits: list[str] | None = None,
    num_workers: int = 4,
    file_format: OutputFormat = "tfrecord",
    config_overrides: dict[str, Any] | None = None,
    running_mode: Literal["direct", "dataflow"] = "direct",
    dry_run: bool = False,
) -> DatasetResult:
    """
    Runs the GEEFlow dataset generation pipeline.

    Args:
        config_path: Path to the Python config file (e.g. "configs/my_config.py").
        dataset_name: TFDS dataset name and version (e.g. "my_dataset:1.0.0").
        output_dir: Root output directory for the TFDS dataset.
        ee_project: Your GCP/GEE project ID.
        splits: Dataset splits to generate. Default: ["train", "val", "test"].
        num_workers: Number of parallel workers (local mode).
        file_format: "tfrecord" or "array_record".
        config_overrides: Dict of key=value overrides for the config.
                          e.g. {"labels_path": "data/new_labels.csv", "scale": 10}
        running_mode: "direct" for local, "dataflow" for GCP.
        dry_run: If True, prints the command without running it.

    Returns:
        DatasetResult with success status and output paths.

    Example:
        result = run_dataset_generation(
            config_path="configs/public/demo.py",
            dataset_name="demo:1.0.0",
            output_dir="C:/GIS/outputs/tfds",
            ee_project="my-gcp-project",
            splits=["train", "val"],
            num_workers=4,
        )
        if result.success:
            print(f"Dataset at: {result.output_dir}")
    """
    if splits is None:
        splits = ["train", "val", "test"]

    # Build config path with overrides
    if config_overrides:
        overrides_str = ",".join(f"{k}={v}" for k, v in config_overrides.items())
        config_arg = f"{config_path}:{overrides_str}"
    else:
        config_arg = config_path

    cmd = [
        "python", "-m", "geeflow.export_beam_tfds",
        f"--config_path={config_arg}",
        f"--tfds_name={dataset_name}",
        f"--output_dir={output_dir}",
        "--logtostderr",
        f"--running_mode={running_mode}",
        f"--splits={','.join(splits)}",
        f"--ee_project={ee_project}",
        f"--file_format={file_format}",
        "--",
        f"--direct_num_workers={num_workers}",
        "--direct_running_mode=multi_threading",
    ]

    print("GEEFlow command:")
    print(" \\\n  ".join(cmd))

    if dry_run:
        print("\n[DRY RUN — command not executed]")
        return DatasetResult(
            success=True, dataset_name=dataset_name,
            output_dir=output_dir, split_paths={}
        )

    try:
        result = subprocess.run(cmd, capture_output=False, text=True)

        split_paths = {}
        ds_name_clean = dataset_name.split(":")[0]
        version = dataset_name.split(":")[-1] if ":" in dataset_name else "0.0.1"
        for split in splits:
            split_dir = os.path.join(output_dir, ds_name_clean, version)
            split_paths[split] = split_dir

        if result.returncode == 0:
            print(f"\n✓ Dataset generated successfully: {dataset_name}")
            print(f"✓ Output: {output_dir}")
            return DatasetResult(
                success=True, dataset_name=dataset_name,
                output_dir=output_dir, split_paths=split_paths
            )
        else:
            return DatasetResult(
                success=False, dataset_name=dataset_name,
                output_dir=output_dir, split_paths={},
                error=f"Process exited with code {result.returncode}"
            )

    except Exception as e:
        return DatasetResult(
            success=False, dataset_name=dataset_name,
            output_dir=output_dir, split_paths={},
            error=str(e)
        )


def run_stats_computation(
    dataset_name: str,
    data_dir: str,
    splits: list[str] | None = None,
    num_workers: int = 4,
    dry_run: bool = False,
) -> StatsResult:
    """
    Computes per-band statistics for a generated GEEFlow TFDS dataset.

    Run this after run_dataset_generation() to get normalization statistics
    (mean, std, min, max, etc.) for each band in the dataset.

    Args:
        dataset_name: TFDS dataset name (e.g. "my_dataset", without version).
        data_dir: Root directory of the TFDS dataset.
        splits: Splits to compute stats for. Default: all three splits.
        num_workers: Number of parallel workers.
        dry_run: If True, prints command without running.

    Returns:
        StatsResult with paths to statistics JSON files.

    Example:
        stats = run_stats_computation(
            dataset_name="demo",
            data_dir="C:/GIS/outputs/tfds",
            splits=["train"],
        )
    """
    if splits is None:
        splits = ["train", "val", "test"]

    cmd = [
        "python", "-m", "geeflow.stats.compute_stats_beam",
        f"--tfds_name={dataset_name}",
        f"--split={','.join(splits)}",
        f"--data_dir={data_dir}",
        "--",
        f"--direct_num_workers={num_workers}",
        "--direct_running_mode=multi_threading",
        "--no_pipeline_type_check",
    ]

    print("Stats command:")
    print(" \\\n  ".join(cmd))

    if dry_run:
        print("\n[DRY RUN — command not executed]")
        return StatsResult(success=True, stats_dir="", stats_files=[])

    try:
        result = subprocess.run(cmd, capture_output=False, text=True)
        stats_dir = os.path.join(data_dir, dataset_name, "stats")

        stats_files = []
        if os.path.exists(stats_dir):
            stats_files = [
                os.path.join(stats_dir, f)
                for f in os.listdir(stats_dir)
                if f.endswith(".json")
            ]

        if result.returncode == 0:
            print(f"\n✓ Statistics computed: {len(stats_files)} files in {stats_dir}")
            return StatsResult(success=True, stats_dir=stats_dir,
                               stats_files=stats_files)
        else:
            return StatsResult(success=False, stats_dir=stats_dir,
                               stats_files=[], error=f"Exit code {result.returncode}")

    except Exception as e:
        return StatsResult(success=False, stats_dir="", stats_files=[], error=str(e))


# ---------------------------------------------------------------------------
# Dataset inspection and conversion
# ---------------------------------------------------------------------------

def inspect_tfds_dataset(
    dataset_name: str,
    data_dir: str,
    split: str = "train",
    n_samples: int = 3,
) -> dict[str, Any]:
    """
    Inspects a GEEFlow TFDS dataset: prints band shapes, dtypes, and sample stats.

    Args:
        dataset_name: TFDS name (e.g. "my_dataset:1.0.0").
        data_dir: Root output directory.
        split: Split to inspect ("train", "val", or "test").
        n_samples: Number of samples to show.

    Returns:
        dict with keys: bands, shapes, dtypes, sample_data.

    Example:
        info = inspect_tfds_dataset(
            dataset_name="demo:1.0.0",
            data_dir="C:/GIS/outputs/tfds",
        )
    """
    try:
        import tensorflow_datasets as tfds
    except ImportError as e:
        raise ImportError("tensorflow_datasets not installed.") from e

    ds = tfds.load(dataset_name, data_dir=data_dir, split=split)

    shapes = {}
    dtypes = {}
    sample_data = {}

    for i, sample in enumerate(ds.take(n_samples)):
        if i == 0:
            for k, v in sample.items():
                shapes[k] = tuple(v.shape)
                dtypes[k] = str(v.dtype)

        sample_data[f"sample_{i}"] = {
            k: {"shape": tuple(v.shape), "min": float(np.min(v.numpy())),
                "max": float(np.max(v.numpy())), "mean": float(np.mean(v.numpy()))}
            for k, v in sample.items()
        }

    print(f"\n{'='*60}")
    print(f"Dataset: {dataset_name}  |  Split: {split}")
    print(f"{'='*60}")
    print(f"{'Band':40s}  {'Shape':15s}  Dtype")
    print("-" * 70)
    for k in sorted(shapes.keys()):
        print(f"{k:40s}  {str(shapes[k]):15s}  {dtypes[k]}")

    print(f"\n{n_samples} samples inspected.")

    return {"bands": list(shapes.keys()), "shapes": shapes,
            "dtypes": dtypes, "sample_data": sample_data}


def tfds_to_geotiff_chips(
    dataset_name: str,
    data_dir: str,
    output_dir: str,
    band_prefix: str = "s2#0/",
    split: str = "train",
    max_chips: int | None = None,
) -> int:
    """
    Converts a GEEFlow TFDS dataset to GeoTIFF chips for geoai training.

    Args:
        dataset_name: TFDS name (e.g. "demo:1.0.0").
        data_dir: Root TFDS output directory.
        output_dir: Directory to write GeoTIFF chips.
        band_prefix: Prefix for selecting source bands (e.g. "s2#0/" for 1st S2 time step).
        split: Dataset split to convert.
        max_chips: If set, limits number of chips exported.

    Returns:
        Number of chips exported.

    Example:
        n = tfds_to_geotiff_chips(
            dataset_name="demo:1.0.0",
            data_dir="C:/GIS/outputs/tfds",
            output_dir="C:/GIS/outputs/chips",
            band_prefix="s2#0/",
        )
        print(f"Exported {n} chips")
    """
    try:
        import tensorflow_datasets as tfds
        import rasterio
    except ImportError as e:
        raise ImportError("tensorflow_datasets and rasterio required.") from e

    os.makedirs(output_dir, exist_ok=True)
    ds = tfds.load(dataset_name, data_dir=data_dir, split=split)

    n = 0
    for i, sample in enumerate(ds):
        if max_chips and i >= max_chips:
            break

        # Collect bands with the given prefix
        band_keys = sorted([k for k in sample.keys() if k.startswith(band_prefix)])
        if not band_keys:
            print(f"WARNING: No bands found with prefix '{band_prefix}'")
            print(f"Available keys: {list(sample.keys())[:10]}")
            break

        # Stack to (H, W, C)
        bands = [np.array(sample[k]).squeeze() for k in band_keys]
        img = np.stack(bands, axis=-1).astype(np.float32)   # (H, W, C)

        chip_path = os.path.join(output_dir, f"chip_{i:06d}.tif")
        h, w, c = img.shape

        with rasterio.open(
            chip_path, "w", driver="GTiff",
            height=h, width=w, count=c, dtype="float32"
        ) as dst:
            for b in range(c):
                dst.write(img[:, :, b], b + 1)

        n += 1
        if (n % 100) == 0:
            print(f"  Exported {n} chips...")

    print(f"✓ Exported {n} chips to: {output_dir}")
    return n


def load_band_stats(
    stats_dir: str,
    source_prefix: str = "train",
) -> dict[str, dict[str, float]]:
    """
    Loads computed band statistics from GEEFlow stats JSON files.

    Returns normalization constants (mean, std) for each band — use with geoai
    or PyTorch datasets for data normalization.

    Args:
        stats_dir: Path to stats/ subdirectory (from run_stats_computation).
        source_prefix: Stats file prefix (split name, e.g. "train").

    Returns:
        Dict mapping band name → {mean, std, min, max, ...}

    Example:
        stats = load_band_stats("C:/GIS/outputs/tfds/demo/1.0.0/stats")
        print(stats["s2_band_0"])  # {"mean": 557.5, "std": 506.7, ...}
    """
    import json

    stats = {}
    if not os.path.exists(stats_dir):
        print(f"WARNING: Stats dir not found: {stats_dir}")
        return {}

    for fname in os.listdir(stats_dir):
        if fname.startswith(source_prefix) and fname.endswith(".json"):
            band_name = fname[len(source_prefix) + 1:].replace(".json", "")
            with open(os.path.join(stats_dir, fname)) as f:
                stats[band_name] = json.load(f)

    print(f"✓ Loaded stats for {len(stats)} bands")
    return stats


# ---------------------------------------------------------------------------
# Demo / sanity check
# ---------------------------------------------------------------------------

def run_demo(ee_project: str, output_dir: str = "/tmp/geeflow_demo") -> DatasetResult:
    """
    Runs the GEEFlow demo pipeline (10 samples, S2+S1+DEM) as a sanity check.

    Args:
        ee_project: Your GCP project ID.
        output_dir: Output directory.

    Returns:
        DatasetResult.

    Example:
        result = run_demo(ee_project="my-gcp-project")
    """
    import importlib.resources as pkg

    # Use the bundled demo config and labels
    demo_config = "geeflow/configs/public/demo.py"
    overrides = {"labels_path": "geeflow/data/demo_labels.csv", "num": "10"}

    print("Running GEEFlow demo (10 samples)...")
    return run_dataset_generation(
        config_path=demo_config,
        dataset_name="demo:1.0.0",
        output_dir=output_dir,
        ee_project=ee_project,
        splits=["train", "val", "test"],
        num_workers=2,
        config_overrides=overrides,
    )


# ---------------------------------------------------------------------------
# If run directly
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    print("geeflow_toolkit.py — GEEFlow Dataset Generation Wrappers")
    print("="*55)
    print("\nAvailable functions:")
    fns = [
        "labels_csv_to_df()         — Create sample locations CSV",
        "build_s2_source_config()   — Configure Sentinel-2 source",
        "build_s1_source_config()   — Configure Sentinel-1 SAR source",
        "build_dem_source_config()  — Configure DEM terrain source",
        "build_hansen_source_config() — Configure Hansen forest change source",
        "build_forest_loss_config() — Full forest loss dataset config",
        "build_urban_change_config()— Full urban change dataset config",
        "run_dataset_generation()   — Execute GEEFlow pipeline",
        "run_stats_computation()    — Compute per-band statistics",
        "inspect_tfds_dataset()     — Inspect generated dataset",
        "tfds_to_geotiff_chips()    — Convert TFDS to GeoTIFF for geoai",
        "load_band_stats()          — Load normalization statistics",
        "run_demo()                 — Sanity check demo pipeline",
    ]
    for fn in fns:
        print(f"  {fn}")

    print("\nExample usage:")
    print("  from geeflow_toolkit import build_forest_loss_config, run_dataset_generation")
    print("  config = build_forest_loss_config('labels.csv', '/tmp/tfds', years=[2022,2023])")
    print("  result = run_dataset_generation('my_config.py', 'dataset:1.0.0', '/tmp/tfds', 'my-gcp-proj')")
