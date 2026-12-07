"""Golden-hour light story: sun from site north, HDRI aligned with the sun, warm light behind openings."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import light  # noqa: E402
import render_core as rc  # noqa: E402
import render_spec as rs  # noqa: E402

SUN = {"lat": -6.81, "lon": 107.62, "datetime": "2026-12-07T17:10", "tz": 7}


def _spec(**kw):
    return {"mood": "golden-hour", "sun": dict(SUN), **kw}


def test_sun_azimuth_comes_from_site_north():
    data = rs.load_data()
    base = rc.lights(_spec(site={"north_deg": 0}), data)
    turned = rc.lights(_spec(site={"north_deg": 30}), data)
    assert 240 < base["sun"]["azimuth_deg"] < 255 and 8 <= base["sun"]["elevation_deg"] <= 12
    assert turned["sun"]["azimuth_deg"] == pytest.approx(base["sun"]["azimuth_deg"] - 30, abs=1e-3)
    assert turned["sun"]["compass_azimuth_deg"] == base["sun"]["azimuth_deg"]
    assert base["north"] == {"deg": 0.0, "source": "spec"}


def test_missing_north_is_marked_as_assumption_and_project_north_is_a_fallback():
    data = rs.load_data()
    assert rc.lights(_spec(), data)["north"] == {"deg": 0.0, "source": "assumption: model +Y is north"}
    assert rc.lights(_spec(project={"north_deg": 15}), data)["north"]["deg"] == 15


def test_site_block_is_checked():
    assert rs.check_site({"north_deg": 12.5}) == []
    assert rs.check_site({"north_deg": "east"}) and rs.check_site({"nort": 1})


def test_golden_hour_has_warm_interior_light_and_aligned_sky():
    mood = rs.load_data()["moods"]["golden-hour"]
    rule = mood["interior"]
    assert rule["kelvin"] == 2700 and rule["w_per_m2"] > 0 and rule["presets"]
    assert mood["hdri_align"] is True and mood["haze"] > 0


def test_hdri_turns_so_its_sun_meets_the_sun_lamp():
    for u, az in ((0.25, 90.0), (0.7, 248.0)):
        rot = light.hdri_rotation(u, az)
        # world direction of the lamp, turned by the mapping node, must hit image column u
        phi = math.radians(90 - az + rot)
        assert (0.5 - math.degrees(math.atan2(math.sin(phi), math.cos(phi))) / 360) % 1 == pytest.approx(u)


def test_panels_stand_behind_each_opening_and_face_out():
    pane = [(10, 0, 0), (10, 2, 0), (10, 2, 3), (10, 0, 3)]
    flat = [(0, 0, 5), (4, 0, 5), (4, 4, 5), (0, 4, 5)]  # a skylight is not a wall opening
    tiny = [(10, 5, 0), (10, 5.2, 0), (10, 5.2, 0.2), (10, 5, 0.2)]
    verts = pane + flat + tiny
    polys = [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9, 10, 11]]
    out = light.panels(verts, polys, centre=(0, 0, 0), rule={"min_area_m2": 0.5, "depth_m": 0.5, "max_lights": 8})
    assert len(out) == 1
    p = out[0]
    assert p["at"] == pytest.approx((9.5, 1, 1.5)) and p["face"] == pytest.approx((1, 0, 0))
    assert sorted(p["size"]) == pytest.approx([2, 3])


def test_backlit_facade_gets_sky_fill_and_stronger_windows_without_a_second_sun():
    mood = rs.load_data()["moods"]["golden-hour"]
    assert mood["sky_fill"] > mood["sky_strength"]  # surfaces get more sky than the camera sees
    assert mood["interior"]["w_per_m2"] >= 150


class _Socket(list):
    default_value = None


class _Node:
    def __init__(self, kind):
        self.kind, self.operation = kind, None
        self.inputs = {k: _Socket() for k in (0, "Strength", "To Min", "To Max")}
        self.outputs = {k: (kind, k) for k in (0, "Is Camera Ray", "Value", "Result")}


class _Tree:
    def __init__(self):
        self.made, self.linked = [], []
        self.nodes, self.links = self, self

    def new(self, a, b=None):
        if b is None:
            node = _Node(a)
            self.made.append(node)
            return node
        self.linked.append((a, b))


def test_sky_fill_splits_camera_rays_from_light_rays():
    tree, bg = _Tree(), _Node("bg")
    assert light.sky_fill(tree, bg, {"sky_strength": 0.5, "sky_fill": 1.4}) == 1.4
    kinds = [n.kind for n in tree.made]
    assert kinds == ["ShaderNodeLightPath", "ShaderNodeMapRange"]
    assert (tree.made[0].outputs["Is Camera Ray"], tree.made[1].inputs[0]) in tree.linked
    assert any(dst is bg.inputs["Strength"] for _, dst in tree.linked)
    flat = _Tree()
    assert light.sky_fill(flat, bg, {"sky_strength": 0.5}) is None and flat.made == []
