"""Site dressing: plants on steep faces, a strip along an edge, and exact points (scatter.py), without Blender."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/3body-render/scripts"))
import scatter as sc  # noqa: E402


def quad(a, b, c, d):
    return [[a, b, c], [a, c, d]]


# a bed 0..10 x 0..10 at z 0, a road 10..14 at z 0, a riser that faces -y at y 0 from z -1 to 0
BED = quad((0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0))
ROAD = quad((10, 0, 0), (14, 0, 0), (14, 10, 0), (10, 10, 0))
RISER = quad((0, 0, -1), (10, 0, -1), (10, 0, 0), (0, 0, 0))
TRIS = np.array(BED + ROAD + RISER, float)
NAMES = ["Bed"] * 2 + ["Road"] * 2 + ["Riser"] * 2


def rule(**kw):
    return {"ids": ["g"], "per_m2": 8, "height_m": [0.1, 0.2], "area": [-1, -1, 15, 11], **kw}


def test_a_vertical_face_gets_plants_that_lean_outward():
    got = sc.surface(TRIS, NAMES, [rule(on=["Riser"], faces=True, slope_deg=[60, 100], lean_deg=100)], 1, None)
    assert len(got) == 80
    assert all(-1 <= i["at"][2] <= 0 and abs(i["at"][1]) < 1e-6 for i in got)
    up = [np.sin(i["tilt"]) * np.array([np.sin(i["turn"]), -np.cos(i["turn"])]) for i in got]
    assert all(u[1] < -0.9 for u in up)  # toward the outward normal (-y)


def test_the_slope_range_selects_the_faces():
    with pytest.raises(ValueError, match="no plant"):
        sc.surface(TRIS, NAMES, [rule(on=["Bed"], faces=True, slope_deg=[60, 100])], 1, None)


def test_an_edge_strip_stays_close_to_the_road():
    got = sc.surface(TRIS, NAMES, [rule(on=["Bed"], near={"layers": ["Road"], "within_m": 0.6})], 1, None)
    assert got and all(9.3 <= i["at"][0] <= 10 for i in got)
    assert min(i["at"][1] for i in got) < 2 and max(i["at"][1] for i in got) > 8


def test_an_edge_strip_without_an_edge_is_a_fault():
    with pytest.raises(ValueError, match="no plant"):
        sc.surface(TRIS, NAMES, [rule(on=["Bed"], near={"layers": ["Water"], "within_m": 0.6})], 1, None)


def test_exact_points_put_a_framing_tree_near_the_eye():
    r = {"on": ["Bed"], "ids": ["t"], "points": [[2, 2]], "height_m": [9, 9]}
    got = sc.surface(TRIS, NAMES, [r], 1, ((2, 3), (8, 8), 3.0))
    assert [(i["at"], i["height"]) for i in got] == [([2, 2, 0.0], 9)]


def test_the_spec_check_accepts_a_points_rule(tmp_path):
    import render_spec as rs
    (tmp_path / "p.json").write_text("[]", encoding="utf-8")
    cfg = {"placements": str(tmp_path / "p.json"), "layers": {"a": {"ids": ["x"]}},
           "scatter": [{"on": ["Bed"], "ids": ["t"], "points": [[1, 1]], "height_m": [9, 9]}, {"on": ["Bed"]}]}
    faults = rs.check_planting(cfg)
    assert len(faults) == 1 and "scatter[1]" in faults[0]


def test_preview_planes_are_dropped_and_a_missing_image_is_a_fault():
    from types import SimpleNamespace as NS
    import planting as pl

    def obj(faces, image="x"):
        node = NS(type="TEX_IMAGE", image=image, outputs=[NS(is_linked=True)])
        mat = NS(name=f"m{faces}", node_tree=NS(nodes=(node,)))
        return NS(data=NS(polygons=[0] * faces), material_slots=[NS(material=mat)])

    class Mat(NS):
        __hash__ = object.__hash__
    plane, plant = obj(1), obj(100)
    for o in (plane, plant):
        o.material_slots = [NS(material=Mat(**vars(o.material_slots[0].material)))]
    near, far = pl.usable([plane, plant], [plane, plant], "a")
    assert near == [plant] and far == [plant]
    plant.material_slots[0].material.node_tree.nodes[0].image = None
    with pytest.raises(ValueError, match="without an image"):
        pl.usable([plant], [plant], "a")


def test_each_edge_point_is_inside_the_band_and_the_strip_thins_outward():
    near = {"layers": ["Bed"], "within_m": 0.6, "fade": 0.9}
    got = sc.surface(TRIS, NAMES, [rule(on=["Road"], per_m2=60, near=near)], 1, None)
    off = [i["at"][0] - 10 for i in got]  # distance from the bed edge into the road
    assert off and max(off) <= 0.6 and all(i["edge_m"] <= 0.6 for i in got)
    assert sum(d < 0.2 for d in off) > 2 * sum(d > 0.4 for d in off)


def test_the_trace_counts_the_plants_of_each_steep_layer():
    got = sc.surface(TRIS, NAMES, [rule(on=["Riser"], faces=True, slope_deg=[60, 100]),
                                   rule(on=["Bed"], near={"layers": ["Road"], "within_m": 0.6})], 1, None)
    r = sc.summary(got)
    assert r["face"] == 80 and r["faces_by_layer"] == {"Riser": 80}
    assert r["edge"] == len(got) - 80 and 0 < r["edge_max_m"] <= 0.6


def test_soil_level_with_a_road_takes_no_plant():
    soil = quad((10, 0, 0.01), (14, 0, 0.01), (14, 10, 0.01), (10, 10, 0.01))  # 1 cm over the road
    tris = np.concatenate([TRIS, np.array(soil, float)])
    got = sc.surface(tris, NAMES + ["Bed"] * 2, [rule(on=["Bed"])], 1, None, ["Road"])
    assert got and max(i["at"][0] for i in got) <= 10


def test_a_face_buried_in_a_road_slab_takes_no_plant():
    cover = quad((0, -2, -0.5), (5, -2, -0.5), (5, 0.5, -0.5), (0, 0.5, -0.5))  # a slab in front of half the riser
    tris = np.concatenate([TRIS, np.array(cover, float)])
    got = sc.surface(tris, NAMES + ["Road"] * 2, [rule(on=["Riser"], faces=True, slope_deg=[60, 100])], 1, None)
    assert got and all(i["at"][0] > 5 or i["at"][2] > -0.54 for i in got)
