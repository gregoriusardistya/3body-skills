"""Offline check of the ring analysis on a synthetic town. Run with QGIS Python: python tests/test_urban.py"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "3body-peta" / "scripts"))
import geopandas as gpd
from shapely.geometry import LineString, box

import urban_rings as ur

CASES = {("", "Warung Bu Ani"): "Pangan harian", ("", "Masjid Al Huda"): "Ibadah", ("dentist", ""): "Kesehatan",
         ("kindergarten", ""): "Pendidikan", ("platform", ""): "Transportasi", ("", "Gg. Masjid"): "Lainnya",
         ("restaurant", "Ayam Bakar"): "Kuliner", ("transportation_service", ""): "Lainnya"}
for (kind, name), want in CASES.items():
    assert ur.kat(kind, name) == want, (kind, name, ur.kat(kind, name))
square = [LineString([(0, 0), (100, 0)]), LineString([(0, 0), (0, 100)])]
assert ur.orientation_order(square) > 0.99

with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    x0, y0, epsg = 792000, 9235000, 32748
    to_ll = lambda geoms: gpd.GeoSeries(geoms, crs=epsg).to_crs(4326)
    streets = [LineString([(x0 + i, y0 + j) for j in range(-600, 601, 100)]) for i in range(-600, 601, 100)]
    streets += [LineString([(x0 + i, y0 + j) for i in range(-600, 601, 100)]) for j in range(-600, 601, 100)]
    elements = [{"type": "way", "tags": {"highway": "residential"},
                 "geometry": [{"lon": x, "lat": y} for x, y in ln.coords]} for ln in to_ll(streets)]
    shop = to_ll([LineString([(x0 + 150, y0), (x0 + 151, y0)])]).iloc[0].coords[0]
    elements.append({"type": "node", "lon": shop[0], "lat": shop[1], "tags": {"shop": "convenience"}})
    (d / "osm.json").write_text(json.dumps({"elements": elements}))
    houses = [box(x0 + i + 20, y0 + j + 20, x0 + i + 30, y0 + j + 30)
              for i in range(-600, 600, 100) for j in range(-600, 600, 100)]
    gpd.GeoDataFrame(geometry=to_ll(houses)).to_file(d / "overture_buildings.gpkg", driver="GPKG")
    gpd.GeoDataFrame({"names.primary": ["Klinik A"], "basic_category": ["clinic"], "confidence": [0.9]},
                     geometry=to_ll([box(x0 - 120, y0, x0 - 119, y0 + 1).centroid])).to_file(
        d / "overture_places.gpkg", driver="GPKG")
    bbox = list(to_ll([box(x0 - 800, y0 - 800, x0 + 800, y0 + 800)]).total_bounds)
    (d / "manifest.json").write_text(json.dumps({"bbox": bbox, "utm_epsg": epsg}))
    site = box(x0 - 20, y0 - 20, x0 + 20, y0 + 20)
    table = ur.run(site, str(d), str(d / "out.gpkg"), rings=[200, 400], log=lambda *_: None)
    assert list(table.cincin) == ["Tapak", "0-200 m", "200-400 m"]
    assert abs(table.luas_ha.sum() - site.buffer(400, 64).area / 1e4) < 0.05  # rings partition the area
    assert table.poi_n.sum() == 2 and table.akses_pangan_pct.iloc[1] > 50
    assert 1.0 <= table.rasio_memutar.iloc[2] <= 1.6
    assert table.simpang_per_ha.iloc[1] > 0
    assert len(gpd.read_file(d / "out.gpkg", layer="sektor")) == 8
print("urban rings: ok")
