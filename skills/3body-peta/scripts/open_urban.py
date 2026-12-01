"""Fetch open urban data for one area of interest, without accounts or extra packages.

Needs GDAL (Parquet driver for Overture), numpy: the QGIS Python has them.
    python open_urban.py --bbox W S E N --out DATA_DIR [--only osm,overture,...] [--force]
In the QGIS console:  from open_urban import fetch; fetch((w, s, e, n), r'DIR')
Every source is independent and cached; manifest.json records source, date, resolution, limits.
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request


def _parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bbox", nargs=4, type=float, required=True, metavar=("W", "S", "E", "N"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", help="comma-separated source names (default: all)")
    ap.add_argument("--force", action="store_true")
    return ap


if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    _parser().parse_args(["--help"])

import numpy as np
from osgeo import gdal

gdal.UseExceptions()
UA = "open-urban-fetch/1.0"
for key, value in {"GDAL_HTTP_USERAGENT": UA, "GDAL_HTTP_TIMEOUT": "90", "AWS_NO_SIGN_REQUEST": "YES",
                   "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "GDAL_HTTP_MAX_RETRY": "2"}.items():
    gdal.SetConfigOption(key, value)

OVERPASS = ("https://overpass-api.de/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter")
S3 = "https://{}.s3.{}.amazonaws.com/{}"
SOURCES = ("osm", "overture", "dem", "worldcover", "population", "ndvi", "lst")


def http(url, data=None, timeout=90, json_body=None):
    headers = {"User-Agent": UA, "Accept": "*/*"}
    if json_body is not None:
        data, headers["Content-Type"] = json.dumps(json_body).encode(), "application/json"
    return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=timeout).read()


def utm_epsg(bbox):
    lon, lat = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
    return (32600 if lat >= 0 else 32700) + int((lon + 180) // 6) + 1


def tile_name(bbox, step):
    """South-west corner of the global tile holding the bbox (single tile only)."""
    lon, lat = int(np.floor(bbox[0] / step) * step), int(np.floor(bbox[1] / step) * step)
    if bbox[2] > lon + step or bbox[3] > lat + step:
        raise ValueError("bbox crosses a tile edge; split the area")
    return ("N" if lat >= 0 else "S"), abs(lat), ("E" if lon >= 0 else "W"), abs(lon)


def clip(url, bbox, path):
    gdal.Translate(path, url, projWin=[bbox[0], bbox[3], bbox[2], bbox[1]], projWinSRS="EPSG:4326",
                   creationOptions=["COMPRESS=DEFLATE"])


def osm(bbox, out, man):
    box = "%f,%f,%f,%f" % (bbox[1], bbox[0], bbox[3], bbox[2])
    keys = "amenity|shop|office|leisure|tourism|healthcare|highway|waterway|building|landuse|public_transport|railway|natural|craft"
    query = '[out:json][timeout:120];(nwr(%s)[~"^(%s)$"~"."];);out tags geom;' % (box, keys)
    errors = []
    for url in OVERPASS:
        try:
            raw = http(url, data=("data=" + urllib.parse.quote(query)).encode(), timeout=180)
            count = len(json.loads(raw)["elements"])
            with open(os.path.join(out, "osm.json"), "wb") as f:
                f.write(raw)
            man.update(source="OpenStreetMap via " + url, license="ODbL", elements=count,
                       limit="volunteer mapped; completeness varies by street and theme")
            return
        except Exception as e:  # mirror down: try the next one
            errors.append("%s: %s" % (url.split("/")[2], e))
    raise RuntimeError("all Overpass mirrors failed: " + " | ".join(errors))


def overture(bbox, out, man, themes=(("places", "place"), ("buildings", "building"))):
    release = json.loads(http("https://stac.overturemaps.org/catalog.json"))["latest"]
    files = {}
    for theme, kind in themes:
        col = json.loads(http("https://stac.overturemaps.org/%s/%s/%s/collection.json" % (release, theme, kind)))
        boxes = col["extent"]["spatial"]["bbox"][1:]  # entry 0 is the whole theme; i+1 matches item i
        items = [l["href"] for l in col["links"] if l["rel"] == "item"]
        if len(boxes) != len(items):
            raise RuntimeError("STAC layout changed: %d boxes vs %d items" % (len(boxes), len(items)))
        hits = [h for h, b in zip(items, boxes)
                if b[0] <= bbox[2] and b[2] >= bbox[0] and b[1] <= bbox[3] and b[3] >= bbox[1]]
        target = os.path.join(out, "overture_%s.gpkg" % theme)
        if os.path.exists(target):
            os.remove(target)
        total = 0
        for href in hits:
            item = json.loads(http(href))
            asset = next(a["href"] for a in item["assets"].values() if a["href"].startswith("http"))
            gdal.VectorTranslate(target, "/vsicurl/" + asset, format="GPKG", spatFilter=tuple(bbox), layerName=theme,
                                 accessMode="append" if os.path.exists(target) else None)
            ds = gdal.OpenEx(target)
            total = ds.GetLayer(0).GetFeatureCount()
        files[theme] = {"features": total, "parts": len(hits)}
    man.update(source="Overture Maps %s" % release, license="CDLA / ODbL per theme", files=files,
               limit="POI confidence < 0.4 is unreliable; building coverage can miss small or dense roofs")


def dem(bbox, out, man):
    ns, lat, ew, lon = tile_name(bbox, 1)
    name = "Copernicus_DSM_COG_10_%s%02d_00_%s%03d_00_DEM" % (ns, lat, ew, lon)
    clip("/vsicurl/" + S3.format("copernicus-dem-30m", "eu-central-1", name + "/" + name + ".tif"),
         bbox, os.path.join(out, "dem.tif"))
    man.update(source="Copernicus DEM GLO-30", resolution_m=30,
               limit="surface model (includes roofs and trees), modelled, not a survey")


def worldcover(bbox, out, man):
    ns, lat, ew, lon = tile_name(bbox, 3)
    key = "v200/2021/map/ESA_WorldCover_10m_2021_v200_%s%02d%s%03d_Map.tif" % (ns, lat, ew, lon)
    clip("/vsicurl/" + S3.format("esa-worldcover", "eu-central-1", key), bbox, os.path.join(out, "worldcover.tif"))
    man.update(source="ESA WorldCover v200", year=2021, resolution_m=10, license="CC BY 4.0",
               limit="10 m classes; small gardens inside dense blocks read as built-up")


def population(bbox, out, man):
    clip("/vsicurl/https://dataforgood-fb-data.s3.amazonaws.com/hrsl-cogs/hrsl_general/hrsl_general-latest.vrt",
         bbox, os.path.join(out, "population.tif"))
    man.update(source="Meta / CIESIN High Resolution Settlement Layer", resolution_m=30, license="CC BY 4.0",
               limit="census redistributed onto detected buildings; vertical housing is likely under-counted")


def search(api, collection, bbox, years=2, cloud=30, limit=100):
    end = dt.date.today()
    body = {"collections": [collection], "bbox": list(bbox), "limit": limit,
            "datetime": "%sT00:00:00Z/%sT23:59:59Z" % (end.replace(year=end.year - years, day=1), end),
            "query": {"eo:cloud_cover": {"lt": cloud}}}
    feats = json.loads(http(api, json_body=body, timeout=60))["features"]
    return sorted(feats, key=lambda f: (f["properties"]["eo:cloud_cover"], f["properties"]["datetime"]))


def warp(url, bbox, res, epsg, resample="bilinear"):
    ds = gdal.Warp("", url, format="MEM", dstSRS="EPSG:%d" % epsg, outputBounds=bbox, outputBoundsSRS="EPSG:4326",
                   xRes=res, yRes=res, resampleAlg=resample, targetAlignedPixels=True)
    return ds, ds.GetRasterBand(1).ReadAsArray()


def write(path, array, like):
    ds = gdal.GetDriverByName("GTiff").Create(path, like.RasterXSize, like.RasterYSize, 1, gdal.GDT_Float32,
                                              ["COMPRESS=DEFLATE"])
    ds.SetGeoTransform(like.GetGeoTransform())
    ds.SetProjection(like.GetProjection())
    band = ds.GetRasterBand(1)
    band.SetNoDataValue(-9999)
    band.WriteArray(np.where(np.isfinite(array), array, -9999).astype("float32"))


def composite(scenes, bbox, res, epsg, reader, want=4, min_clear=0.9):
    """Per-pixel median of the clearest scenes, judged inside the AOI (not by scene-wide cloud)."""
    stack, used, like = [], [], None
    for scene in scenes[:30]:
        try:
            ds, value, clear = reader(scene, bbox, res, epsg)
        except Exception:
            continue
        if clear.mean() < min_clear:
            continue
        like = like or ds
        stack.append(np.where(clear, value, np.nan))
        used.append(scene["properties"]["datetime"][:10])
        if len(stack) >= want:
            break
    if not stack:
        raise RuntimeError("no scene is clear over the area")
    with np.errstate(all="ignore"):
        return like, np.nanmedian(np.stack(stack), axis=0), used


def read_ndvi(scene, bbox, res, epsg):
    a = scene["assets"]
    _, scl = warp("/vsicurl/" + a["scl"]["href"], bbox, res, epsg, "near")
    if np.isin(scl, (4, 5, 6, 7)).mean() < 0.9:  # reject before paying for the 10 m bands
        raise ValueError("cloudy over the area")
    ds, red = warp("/vsicurl/" + a["red"]["href"], bbox, res, epsg)
    _, nir = warp("/vsicurl/" + a["nir"]["href"], bbox, res, epsg)
    red, nir = red.astype("float32"), nir.astype("float32")
    # earth-search COGs of baseline >= 04.00 may or may not have the +1000 offset removed
    if not scene["properties"].get("earthsearch:boa_offset_applied", False) \
            and float(scene["properties"].get("s2:processing_baseline", 0)) >= 4:
        red, nir = red - 1000, nir - 1000
    value = (nir - red) / np.maximum(nir + red, 1)
    return ds, value, np.isin(scl, (4, 5, 6, 7)) & (red > 0)


def ndvi(bbox, out, man):
    scenes = search("https://earth-search.aws.element84.com/v1/search", "sentinel-2-l2a", bbox)
    like, value, used = composite(scenes, bbox, 10, utm_epsg(bbox), read_ndvi)
    write(os.path.join(out, "ndvi.tif"), value, like)
    man.update(source="Sentinel-2 L2A (Element84 earth-search)", resolution_m=10, dates=used,
               limit="median of clear scenes; seasonal")


def lst(bbox, out, man):
    token = json.loads(http("https://planetarycomputer.microsoft.com/api/sas/v1/token/landsat-c2-l2"))["token"]

    def reader(scene, bbox, res, epsg):
        a = scene["assets"]
        ds, raw = warp("/vsicurl/" + a["lwir11"]["href"] + "?" + token, bbox, res, epsg)
        _, qa = warp("/vsicurl/" + a["qa_pixel"]["href"] + "?" + token, bbox, res, epsg, "near")
        celsius = raw.astype("float32") * 0.00341802 + 149.0 - 273.15
        return ds, celsius, (raw > 0) & ((qa.astype("uint16") & 0b11110) == 0)  # cirrus, cloud, shadow

    scenes = search("https://planetarycomputer.microsoft.com/api/stac/v1/search", "landsat-c2-l2", bbox)
    scenes = [s for s in scenes if "lwir11" in s["assets"]]
    like, value, used = composite(scenes, bbox, 30, utm_epsg(bbox), reader, want=6)
    write(os.path.join(out, "lst.tif"), value, like)
    man.update(source="Landsat 8/9 Collection 2 L2 surface temperature (Planetary Computer)", resolution_m=30,
               native_resolution_m=100, dates=used,
               limit="late-morning surface temperature, not air temperature; compare areas, not single pixels")


def fetch(bbox, out, only=SOURCES, force=False, log=print):
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "manifest.json")
    manifest = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    manifest["bbox"], manifest["utm_epsg"] = [round(v, 6) for v in bbox], utm_epsg(bbox)
    for name in only:
        old = manifest.get(name, {})
        if old.get("ok") and old.get("bbox") == manifest["bbox"] and not force:
            log("%-11s cached (%s)" % (name, old["fetched"]))
            continue
        entry, start = {}, time.time()
        try:
            globals()[name](manifest["bbox"], out, entry)
            entry.update(ok=True, fetched=str(dt.date.today()), bbox=manifest["bbox"])
            log("%-11s ok %.0f s" % (name, time.time() - start))
        except Exception as e:
            entry = {"ok": False, "error": str(e)[:300]}
            log("%-11s FAILED %s" % (name, entry["error"]))
        manifest[name] = entry
        with open(path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=1)
    return manifest


if __name__ == "__main__":
    args = _parser().parse_args()
    args.only = ",".join(SOURCES) if args.only is None else args.only
    result = fetch(args.bbox, args.out, args.only.split(","), args.force)
    raise SystemExit(0 if all(result[n]["ok"] for n in args.only.split(",")) else 1)
