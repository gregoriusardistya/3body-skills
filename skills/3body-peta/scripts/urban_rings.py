"""Distance-ring intelligence around a site, from the folder written by open_urban.py.

    from urban_rings import run; run(site_polygon_in_utm, r'DATA_DIR', r'OUT.gpkg', rings=range(100, 801, 100))
    python urban_rings.py --site FILE --layer NAME --data DATA_DIR --out OUT.gpkg
Needs geopandas, networkx, scipy, GDAL (all in the QGIS Python). Everything is metric (UTM from the manifest).
Output layers: batas, cincin (one row per ring with every metric), sektor (eight compass wedges), massa, jalan, air, hijau, poi, jaringan,
simpang, isokron, grid; plus <out>_profil.csv.
"""
import argparse
import json
import math
import os
import re
import sys


def _parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for flag in ("site", "data", "out"):
        ap.add_argument("--" + flag, required=True)
    ap.add_argument("--layer")
    ap.add_argument("--max-radius", type=int, default=800)
    ap.add_argument("--step", type=int, default=100)
    return ap


if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    _parser().parse_args(["--help"])

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
import shapely
from osgeo import gdal
from scipy.spatial import cKDTree
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import polygonize, unary_union

NEEDS = {"pangan": "Pangan harian", "sehat": "Kesehatan", "didik": "Pendidikan", "ibadah": "Ibadah",
         "komunitas": "Komunitas & olahraga", "angkutan": "Transportasi"}
ROAD_CLASS = {"trunk": "1 Arteri", "primary": "1 Arteri", "secondary": "2 Kolektor", "tertiary": "2 Kolektor",
              "residential": "3 Lokal", "unclassified": "3 Lokal", "living_street": "3 Lokal", "road": "3 Lokal",
              "service": "4 Servis", "footway": "5 Gang", "path": "5 Gang", "pedestrian": "5 Gang",
              "steps": "5 Gang", "track": "5 Gang", "cycleway": "5 Gang"}
LANDCOVER = {10: "pohon", 20: "semak", 30: "rumput", 40: "tani", 50: "terbangun", 60: "terbuka", 80: "air"}


def kat(basic, name):
    """POI category from an Overture/OSM type string and an Indonesian or English name (order matters)."""
    n, c = (name or "").lower(), (basic or "").lower()

    def has(*k):
        return any(re.search(x, n) for x in k)

    def typ(*k):
        return any(x in c for x in k)

    if re.match(r"gg\b|gg\.", n):
        return "Lainnya"
    if has(r"oyo", r"capital o", r"apart", r"\bkost?\b", r"hotel", r"sewa unit", r"rooms?\b", r"propert") or c in (
            "hotel", "lodging", "private_lodging", "real_estate_service", "accommodation", "guest_house"):
        return "Sewa & penginapan"
    if has(r"masjid", r"mesjid", r"mosque", r"gereja", r"church", r"mushol") or typ("worship"):
        return "Ibadah"
    if has(r"laundry", r"salon", r"barber", r"pangkas", r"cukur", r"service ", r"reparasi", r"\brepair", r"jahit",
           r"law firm", r"hukum", r"cetak", r"percetakan", r"sablon", r"konveksi", r"pet ?shop", r"cat shop"):
        return "Jasa harian"
    if has(r"\bsd\b", r"\bsdn\b", r"\bsmp", r"\bsma", r"\bsmk", r"\btk\b", r"\bpaud\b", r"sekolah", r"madrasah",
           r"pesantren", r"universi") or typ("school", "college", "kindergarten", "learning", "education",
                                             "tutoring", "preschool", "campus"):
        return "Pendidikan"
    if has(r"apotek", r"klinik", r"\brs\b", r"rumah sakit", r"puskesmas", r"bidan", r"dokter", r"medika") or typ(
            "hospital", "health", "clinic", "pharmacy", "dental", "dentist", "diagnostic", "doctor", "medicine"):
        return "Kesehatan"
    if has(r"\bbank", r"\batm\b", r"pegadaian") or typ("bank", "atm", "financial"):
        return "Keuangan"
    if has(r"pasar", r"warung", r"alfamart", r"indomaret", r"minimart", r"frozen", r"sembako") and not has(
            r"ayam", r"kopi") or c in ("convenience_store", "supermarket", "marketplace", "convenience",
                                       "grocery_store", "food_and_beverage_store", "warehouse_club_store"):
        return "Pangan harian"
    if typ("restaurant", "eatery", "cafe", "coffee", "fast_food", "food", "bakery") or c == "bar" or has(
            r"kopi", r"coffee", r"ayam", r"nasi", r"bakso", r"baso", r"warteg"):
        return "Kuliner"
    if re.search(r"community|civic|^sport|_sport|^park$|gym|social|government_office|courthouse|pitch|^garden$", c) \
            or has(r"kamling", r"gsg", r"balai", r"posyandu", r"\brw\b", r"futsal"):
        return "Komunitas & olahraga"
    if c in ("platform", "stop_position", "bus_stop", "taxi", "transit_stop", "bus_station", "station"):
        return "Transportasi"
    if typ("salon", "beauty", "laundry", "repair", "printing", "professional", "technical", "home_service", "pet",
           "attorney", "wellness", "design", "media", "rental", "automotive_service", "vehicle_service", "tyres",
           "mobile_phone"):
        return "Jasa harian"
    if typ("store", "shop", "dealer", "mall", "car"):
        return "Perdagangan lain"
    return "Lainnya"


def entropy(counts):
    p = np.array([c for c in counts if c > 0], float)
    p /= p.sum() if p.size else 1
    return float(-(p * np.log(p)).sum()) if p.size else 0.0


def orientation_order(lines, bins=36):
    """Boeing (2019): 0 = bearings in every direction, 1 = a single orthogonal grid."""
    hist = np.zeros(bins)
    for ln in lines:
        xy = np.asarray(ln.coords)
        for (dx, dy) in np.diff(xy, axis=0):
            angle = math.degrees(math.atan2(dx, dy))
            for b in (angle % 360, (angle + 180) % 360):
                hist[int((b + 180 / bins) % 360 // (360 / bins))] += math.hypot(dx, dy)
    if not hist.sum():
        return np.nan
    h, grid, top = entropy(hist), math.log(4), math.log(bins)
    return round(1 - ((max(h, grid) - grid) / (top - grid)) ** 2, 3)


def read_osm(path, epsg):
    rows = {"jalan": [], "air": [], "hijau": [], "poi": []}
    for e in json.load(open(path, encoding="utf-8"))["elements"]:
        t = e.get("tags", {})
        if e["type"] == "node":
            pts = [(e["lon"], e["lat"])]
        elif "geometry" in e:
            pts = [(p["lon"], p["lat"]) for p in e["geometry"]]
        else:
            pts = []
        closed = len(pts) > 3 and pts[0] == pts[-1]
        kind = (t.get("amenity") or t.get("shop") or t.get("healthcare") or t.get("office") or t.get("leisure")
                or ("platform" if t.get("public_transport") == "platform" or t.get("highway") == "bus_stop" else None))
        if kind and pts and kind not in ("parking", "parking_space", "bench", "waste_basket", "toilets", "pitch"):
            rows["poi"].append(dict(nama=t.get("name") or "", jenis=kind, sumber="OSM", keyakinan=np.nan,
                                    geometry=Point(np.mean(pts, axis=0))))
        if e["type"] == "way" and len(pts) > 1:
            hw = t.get("highway", "")
            cls = ROAD_CLASS.get(hw.replace("_link", ""))
            if cls:
                if re.match(r"(?i)\s*(gg\b|gg\.|gang\b)", t.get("name", "")) or t.get("service") == "alley":
                    cls = "5 Gang"
                rows["jalan"].append(dict(nama=t.get("name") or "", highway=hw, hirarki=cls, geometry=LineString(pts)))
            if t.get("waterway") in ("river", "stream", "canal", "drain", "ditch"):
                rows["air"].append(dict(nama=t.get("name") or "", jenis=t["waterway"], geometry=LineString(pts)))
        green = t.get("leisure") in ("park", "garden", "pitch", "playground") or t.get("landuse") in (
            "grass", "recreation_ground", "cemetery", "farmland", "forest", "meadow") or t.get("natural") == "wood"
        if green:
            rings = [pts] if e["type"] == "way" else []
            if e["type"] == "relation":
                outer = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in e.get("members", [])
                         if m.get("role") == "outer" and len(m.get("geometry", [])) > 1]
                rings = [list(p.exterior.coords) for p in polygonize(unary_union(outer))] if outer else []
            for r in rings:
                if len(r) > 3 and (closed or e["type"] == "relation"):
                    rows["hijau"].append(dict(jenis=t.get("leisure") or t.get("landuse") or t.get("natural"),
                                              geometry=Polygon(r)))
    out = {}
    for name, recs in rows.items():
        out[name] = gpd.GeoDataFrame(recs or [], geometry="geometry" if recs else [], crs=4326).to_crs(epsg)
    return out


def pois(data, osm_poi, epsg, min_conf=0.4):
    ov = gpd.read_file(os.path.join(data, "overture_places.gpkg")).to_crs(epsg)
    ov = ov[ov.confidence >= min_conf]
    name_col = "names.primary" if "names.primary" in ov.columns else "names"
    recs = [dict(nama=r[name_col] or "", jenis=r.get("basic_category") or "", sumber="Overture",
                 keyakinan=round(float(r.confidence), 2), geometry=r.geometry) for _, r in ov.iterrows()]
    f = gpd.GeoDataFrame(recs + osm_poi.to_dict("records"), geometry="geometry", crs=epsg)
    f["nama"] = f.nama.fillna("").astype(str)
    f["jenis"] = f.jenis.fillna("").astype(str)
    f["kategori"] = [kat(j, n) for j, n in zip(f.jenis, f.nama)]
    # duplicates: same category and same name within 40 m, or an unnamed point within 12 m
    keys = [re.sub(r"[^a-z0-9]", "", n.lower()) for n in f.nama]
    cats, geoms, sindex, keep = f.kategori.to_numpy(), f.geometry.to_numpy(), f.sindex, np.zeros(len(f), bool)
    for i, g in enumerate(geoms):
        near = sindex.query(g.buffer(40 if keys[i] else 12), predicate="intersects")
        keep[i] = not any(keep[k] and cats[k] == cats[i] and (not keys[i] or keys[k] == keys[i]) for k in near)
    return f[keep].reset_index(drop=True)


def graph(roads):
    g = nx.Graph()
    for r in roads.itertuples():
        cs = [(round(x, 1), round(y, 1)) for x, y in r.geometry.coords]
        for u, v in zip(cs[:-1], cs[1:]):
            if u != v:
                g.add_edge(u, v, length=math.dist(u, v), hirarki=r.hirarki, nama=r.nama)
    return g.subgraph(max(nx.connected_components(g), key=len)).copy()


def distances(g, tree, nodes, points, cutoff=None):
    """Network distance from the nearest of `points` to every node (walk to the network included)."""
    h = g.copy()
    for p in points:
        d, i = tree.query((p.x, p.y))
        n = tuple(nodes[i])
        if not h.has_edge("SRC", n) or h["SRC"][n]["length"] > d:
            h.add_edge("SRC", n, length=float(d))
    return nx.single_source_dijkstra_path_length(h, "SRC", weight="length", cutoff=cutoff) if len(points) else {}


def pixels(path, epsg):
    """Pixel centres in the project CRS and their values."""
    ds = gdal.Open(path)
    a = ds.ReadAsArray().astype("float64")
    nodata = ds.GetRasterBand(1).GetNoDataValue()
    if nodata is not None:
        a[a == nodata] = np.nan
    gt = ds.GetGeoTransform()
    cols, rows = np.meshgrid(np.arange(ds.RasterXSize) + 0.5, np.arange(ds.RasterYSize) + 0.5)
    xs, ys = gt[0] + cols * gt[1], gt[3] + rows * gt[5]
    pts = gpd.GeoSeries(gpd.points_from_xy(xs.ravel(), ys.ravel()), crs=ds.GetProjection()).to_crs(epsg)
    return np.c_[pts.x, pts.y], a.ravel(), (gt, a.shape, ds.GetProjection())


def population_cells(path, epsg):
    ds = gdal.Open(path)
    a, gt = ds.ReadAsArray(), ds.GetGeoTransform()
    cells = [(float(a[r, c]), box(gt[0] + c * gt[1], gt[3] + (r + 1) * gt[5], gt[0] + (c + 1) * gt[1], gt[3] + r * gt[5]))
             for r in range(a.shape[0]) for c in range(a.shape[1]) if np.isfinite(a[r, c]) and a[r, c] > 0]
    return gpd.GeoDataFrame({"jiwa": [v for v, _ in cells]}, geometry=[g for _, g in cells], crs=4326).to_crs(epsg)


def share(areas, cells):
    """Area-weighted sum of a count carried by cells (population) inside each area."""
    full = cells.area.to_numpy()
    out = []
    for a in areas:
        i = cells.sindex.query(a, predicate="intersects")
        out.append(float((cells.jiwa.to_numpy()[i] * shapely.area(shapely.intersection(cells.geometry.to_numpy()[i], a))
                          / full[i]).sum()))
    return out


def zonal(raster, areas, fn=np.nanmean):
    xy, values, _ = raster
    out = []
    for a in areas:
        inside = values[shapely.contains_xy(a, xy[:, 0], xy[:, 1])]
        inside = inside[np.isfinite(inside)]
        out.append(float(fn(inside)) if inside.size else np.nan)
    return out


def metrics(areas, massa, jalan, poi, nodes_x, cells, rasters):
    """One row of indicators per polygon; used for rings and for grid cells."""
    rows = []
    bi, ri, pi = massa.sindex, jalan.sindex, poi.sindex
    for a in areas:
        ha = a.area / 1e4
        b = massa.geometry.to_numpy()[bi.query(a, predicate="intersects")]
        clipped = shapely.area(shapely.intersection(b, a)) if len(b) else np.array([])
        inside = b[shapely.contains(a, shapely.centroid(b))] if len(b) else b
        lines = shapely.intersection(jalan.geometry.to_numpy()[ri.query(a, predicate="intersects")], a)
        parts = [p for ln in lines for p in getattr(ln, "geoms", [ln]) if p.geom_type == "LineString"]
        cats = poi.kategori.to_numpy()[pi.query(a, predicate="contains")]
        count = pd.Series(cats, dtype=object).value_counts()
        named = [int(v) for k, v in count.items() if k != "Lainnya"]
        row = {"luas_ha": round(ha, 2), "massa_n": len(inside), "massa_per_ha": round(len(inside) / ha, 1),
               "tutupan_bangunan_pct": round(float(clipped.sum()) / a.area * 100, 1),
               "massa_median_m2": round(float(np.median(shapely.area(inside)))) if len(inside) else 0,
               "jalan_m_per_ha": round(sum(p.length for p in parts) / ha, 1),
               "simpang_per_ha": round(int(shapely.contains_xy(a, nodes_x[:, 0], nodes_x[:, 1]).sum()) / ha, 2),
               "orientasi_teratur": orientation_order(parts), "poi_n": int(len(cats)),
               "poi_per_ha": round(len(cats) / ha, 2),
               "poi_ragam": round(entropy(named) / math.log(len(NEEDS) + 5), 3)}
        row.update({"poi_" + key: int(count.get(cat, 0)) for key, cat in NEEDS.items()})
        rows.append(row)
    table = pd.DataFrame(rows)
    if cells is not None:
        table["penduduk_hrsl"] = np.round(share(areas, cells))
        table["jiwa_per_ha"] = (table.penduduk_hrsl / table.luas_ha).round()
    for column, key in (("ndvi", "ndvi"), ("suhu_permukaan_c", "lst"), ("elevasi_m", "dem")):
        if key in rasters:
            table[column] = np.round(zonal(rasters[key], areas), 3 if key == "ndvi" else 1)
    if "ndvi" in rasters:
        table["vegetasi_pct"] = np.round(zonal(rasters["ndvi"], areas, lambda v: (v > 0.35).mean() * 100), 1)
    if "worldcover" in rasters:
        for code, label in LANDCOVER.items():
            table["lc_" + label + "_pct"] = np.round(
                zonal(rasters["worldcover"], areas, lambda v, c=code: (v == c).mean() * 100), 1)
    return table


def multi(g):
    parts = [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 0.5]
    return MultiPolygon(parts)


def run(site, data, out, rings=range(100, 801, 100), cell=100, betweenness_k=500, log=print):
    manifest = json.load(open(os.path.join(data, "manifest.json"), encoding="utf-8"))
    epsg, rings = manifest["utm_epsg"], list(rings)
    limit = site.buffer(rings[-1], 64)
    data_box = box(*manifest["bbox"])
    if not gpd.GeoSeries([data_box], crs=4326).to_crs(epsg).iloc[0].contains(limit):
        raise ValueError("the data bbox does not cover the largest ring; fetch a larger area")
    osm = read_osm(os.path.join(data, "osm.json"), epsg)
    massa = gpd.read_file(os.path.join(data, "overture_buildings.gpkg")).to_crs(epsg)
    keep = [c for c in ("height", "num_floors", "class") if c in massa.columns]
    massa = massa[keep + ["geometry"]]
    massa = massa[massa.intersects(limit.buffer(150))].reset_index(drop=True)
    massa["geometry"] = massa.geometry.make_valid()
    roads = osm["jalan"][osm["jalan"].intersects(limit.buffer(300))].reset_index(drop=True)
    poi = pois(data, osm["poi"], epsg)
    poi = poi[poi.within(limit.buffer(400))].reset_index(drop=True)
    log("massa %d, ruas %d, poi %d" % (len(massa), len(roads), len(poi)))

    g = graph(roads)
    nodes = np.array(list(g.nodes))
    tree = cKDTree(nodes)
    entry = [Point(p) for p in nodes if site.buffer(25).contains(Point(p))] or [site.centroid]
    from_site = distances(g, tree, nodes, entry)
    between = nx.edge_betweenness_centrality(g, k=min(betweenness_k, len(g)), weight="length", seed=1)
    edges = []
    for u, v, a in g.edges(data=True):
        edges.append(dict(hirarki=a["hirarki"], nama=a["nama"], panjang_m=round(a["length"], 1),
                          antara=between.get((u, v), between.get((v, u), 0.0)),
                          jarak_site_m=round((from_site.get(u, 9e9) + from_site.get(v, 9e9)) / 2),
                          geometry=LineString([u, v])))
    edges = gpd.GeoDataFrame(edges, crs=epsg)
    edges["peringkat_antara"] = edges.antara.rank(pct=True).round(3)
    cross = [dict(derajat=d, geometry=Point(n)) for n, d in g.degree() if d >= 3]
    cross = gpd.GeoDataFrame(cross, crs=epsg)
    nodes_x = np.c_[cross.geometry.x, cross.geometry.y]

    # per building: walking distance back to the site and to each basic need
    centres = massa.geometry.representative_point()
    snap_d, snap_i = tree.query(np.c_[centres.x, centres.y])
    keys = [tuple(nodes[i]) for i in snap_i]
    targets = {"site": from_site}
    for key, cat in NEEDS.items():
        targets[key] = distances(g, tree, nodes, list(poi.geometry[poi.kategori == cat]))
    for key, table in targets.items():
        massa["j_" + key] = [round(table.get(n, 9999) + d) for n, d in zip(keys, snap_d)]
    massa["kebutuhan_400m"] = sum((massa["j_" + k] <= 400).astype(int) for k in NEEDS)
    massa["jarak_lurus_site_m"] = shapely.distance(centres.to_numpy(), site).round()

    # walksheds: what a walk of r metres reaches, against the r metre circle
    iso = []
    for r in rings:
        reach = [e.geometry for e in edges.itertuples() if e.jarak_site_m <= r]
        shed = unary_union([site.buffer(30)] + [ln.buffer(35, 4) for ln in reach]).intersection(limit)
        iso.append(dict(jarak_m=r, luas_ha=round(shed.area / 1e4, 1),
                        rasio_jangkauan=round(min(shed.area / site.buffer(r).area, 1), 3), geometry=multi(shed)))
    iso = gpd.GeoDataFrame(iso, crs=epsg)

    rasters = {}
    for key in ("ndvi", "lst", "dem", "worldcover"):
        path = os.path.join(data, key + ".tif")
        if os.path.exists(path):
            rasters[key] = pixels(path, epsg)
    cells = population_cells(os.path.join(data, "population.tif"), epsg) \
        if os.path.exists(os.path.join(data, "population.tif")) else None

    inner, areas, labels = site, [site], [("Tapak", 0, 0)]
    for a, b in zip([0] + rings[:-1], rings):
        outer = site.buffer(b, 64)
        areas.append(outer.difference(inner))
        labels.append(("%d-%d m" % (a, b), a, b))
        inner = outer
    table = metrics(areas, massa, roads, poi, nodes_x, cells, rasters)
    dist = massa.jarak_lurus_site_m
    extra = []
    for name, a, b in labels:
        part = massa[(dist <= 0)] if b == 0 else massa[(dist > a) & (dist <= b)]
        far = part[part.jarak_lurus_site_m >= 50]
        row = {"cincin": name, "dari_m": a, "sampai_m": b}
        row["rasio_memutar"] = round(float((far.j_site / far.jarak_lurus_site_m).median()), 2) if len(far) else np.nan
        for key in NEEDS:
            row["akses_%s_pct" % key] = round(float((part["j_" + key] <= 400).mean() * 100), 1) if len(part) else np.nan
        row["rasio_jangkauan"] = float(iso.rasio_jangkauan[iso.jarak_m == b].iloc[0]) if b else np.nan
        extra.append(row)
    table = pd.concat([pd.DataFrame(extra), table], axis=1)
    rings_gdf = gpd.GeoDataFrame(table, geometry=[multi(a) for a in areas], crs=epsg)

    # eight compass sectors: which direction the surroundings differ
    c, reach = site.centroid, rings[-1] * 3
    wedges = []
    for i, name in enumerate(("Utara", "Timur Laut", "Timur", "Tenggara", "Selatan", "Barat Daya", "Barat", "Barat Laut")):
        arc = [math.radians(i * 45 + a) for a in (-22.5, -11.25, 0, 11.25, 22.5)]
        wedge = Polygon([(c.x, c.y)] + [(c.x + reach * math.sin(a), c.y + reach * math.cos(a)) for a in arc])
        wedges.append((name, wedge.intersection(limit).difference(site)))
    sectors = metrics([w for _, w in wedges], massa, roads, poi, nodes_x, cells, rasters)
    sectors.insert(0, "sektor", [n for n, _ in wedges])
    for key in NEEDS:
        sectors["akses_%s_pct" % key] = [round(float((massa["j_" + key][shapely.contains(w, centres.to_numpy())] <= 400)
                                                     .mean() * 100), 1) for _, w in wedges]
    sectors = gpd.GeoDataFrame(sectors, geometry=[multi(w) for _, w in wedges], crs=epsg)

    minx, miny, maxx, maxy = limit.bounds
    squares = [box(x, y, x + cell, y + cell) for x in np.arange(math.floor(minx / cell) * cell, maxx, cell)
               for y in np.arange(math.floor(miny / cell) * cell, maxy, cell)]
    squares = [s.intersection(limit) for s in squares]
    squares = [multi(s) for s in squares if s.area >= 0.25 * cell * cell]
    grid = gpd.GeoDataFrame(metrics(squares, massa, roads, poi, nodes_x, cells, rasters), geometry=squares, crs=epsg)

    if os.path.exists(out):
        os.remove(out)
    layers = {"batas": gpd.GeoDataFrame({"radius_m": [rings[-1]], "luas_ha": [round(limit.area / 1e4, 1)]},
                                        geometry=[limit], crs=epsg),
              "cincin": rings_gdf, "sektor": sectors, "grid": grid, "isokron": iso, "massa": massa, "jalan": roads,
              "air": osm["air"][osm["air"].intersects(limit.buffer(300))],
              "hijau": osm["hijau"][osm["hijau"].intersects(limit.buffer(300))],
              "poi": poi, "jaringan": edges, "simpang": cross}
    for name, layer in layers.items():
        if len(layer):
            layer.to_file(out, layer=name, driver="GPKG")
        else:
            log("lapisan kosong, dilewati: " + name)
    table.to_csv(os.path.splitext(out)[0] + "_profil.csv", index=False, encoding="utf-8")
    return table


if __name__ == "__main__":
    args = _parser().parse_args()
    meta = json.load(open(os.path.join(args.data, "manifest.json"), encoding="utf-8"))
    shape_ = gpd.read_file(args.site, layer=args.layer).to_crs(meta["utm_epsg"]).union_all()
    print(run(shape_, args.data, args.out, range(args.step, args.max_radius + 1, args.step)).to_string())
