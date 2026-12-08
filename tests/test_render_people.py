"""people.py and passes.py: the parts that need no Blender."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import passes  # noqa: E402
import people  # noqa: E402
import render_check  # noqa: E402

WALKER = {"asset": "Entourage/x.png", "kind": "cutout", "at": [1, 2], "height_m": 1.7, "face": "camera",
          "activity": "walking", "license": "free for visualisation"}


def faults(**change):
    return people.check([{**WALKER, **change}])


def test_a_complete_person_passes():
    assert people.check([WALKER]) == [] and people.check(None) == []


def test_bad_fields_are_faults():
    for change in ({"kind": "png"}, {"height_m": 4}, {"face": "north"}, {"license": ""}, {"asset": 3},
                   {"at": [1]}, {"along": {"layer": "r"}}):
        assert faults(**change), change


def test_one_3d_asset_stands_once():
    a = {**WALKER, "kind": "3d", "asset": "bk_a"}
    assert any("bk_a" in f for f in people.check([a, {**a, "at": [3, 3]}]))
    along = {k: v for k, v in a.items() if k != "at"}
    assert people.check([{**along, "along": {"layer": "r", "count": 2, "spacing_m": 2, "side": "left", "offset_m": 0.3}}])


def test_along_walks_forward_and_keeps_the_offset_inside_the_edge():
    road = lambda x, y: -3.0 <= y <= 3.0
    got = people.along_points(road, eye=(10, 0), target=(0, 0), count=3, spacing_m=2.0, side="right", offset_m=0.5)
    assert len(got) == 3
    assert [round(x, 1) for x, _ in got] == [7.0, 5.0, 3.0]  # first station 3 m ahead of the camera
    assert all(abs(y - 2.5) <= 0.11 for _, y in got)  # right of a view toward -x is +y


def test_front_of_an_asset_turns_to_the_camera_or_to_a_heading():
    front = lambda turn: (np.sin(turn), -np.cos(turn))  # front is -Y
    assert np.allclose(front(people.turn("camera", (0, 0), (5, 0))), (1, 0))
    assert np.allclose(front(people.turn(180, (0, 0), (5, 0))), (-1, 0))


def test_alpha_box_cuts_the_empty_margin():
    a = np.zeros((10, 8))
    a[2:9, 3:5] = 1  # rows from the bottom (Blender pixel order)
    assert people.alpha_box(a) == (3 / 8, 2 / 10, 5 / 8, 9 / 10)


def test_near_the_eye_or_over_the_entrance_is_refused():
    eye = (0, 0)
    assert people.placement_faults("p", (1, 0), eye, None, [])
    assert people.placement_faults("p", (5, 0), eye, (0.4, 0.2, 0.6, 0.5), [(0.45, 0.3, 0.55, 0.4)])
    assert not people.placement_faults("p", (5, 0), eye, (0.1, 0.0, 0.2, 0.3), [(0.45, 0.3, 0.55, 0.4)])


def test_pass_list_and_file_names(tmp_path):
    assert passes.check(["beauty", "alpha", "depth", "mist"]) == [] and passes.check(None) == []
    assert passes.check(["beauty", "normal"])
    names = passes.names(tmp_path / "round3.png", ["beauty", "alpha", "depth", "mist"])
    assert [p.name for p in names.values()] == ["round3.beauty.png", "round3.alpha.png", "round3.depth.exr",
                                                "round3.mist.png"]


def test_channels_are_found_by_pass_name():
    ch = ["ViewLayer.Combined.R", "ViewLayer.Combined.A", "ViewLayer.Depth.Z", "ViewLayer.Mist.Z"]
    assert [passes.channel(ch, p) for p in ("alpha", "depth", "mist")] == [1, 2, 3]


def test_render_check_judges_person_sizes_from_bbox_by_category():
    t = {"bbox_by_category": {"person": {"a": 1.7, "b": 1.6, "giant": 9.0}}}
    assert any("giant" in f for f in render_check.scene_faults(t))


def test_render_code_imports_every_module_it_reloads():
    import re
    import blender_client
    code = blender_client.render_code("s.json")
    names = lambda text: set(re.findall(r"\w+", text))
    imported = set().union(*(names(line) for line in code.splitlines() if line.startswith("import ")))
    assert names(code.split("for m in (")[1].split("): importlib")[0]) <= imported


def test_the_entrance_is_the_door_nearest_the_camera_aim():
    doors = [(0.1, 0.3, 0.12, 0.4), (0.46, 0.4, 0.55, 0.45), (1.4, 0.3, 1.5, 0.4)]
    assert people.entrance(doors, 0.5) == [doors[1]]
