"""R3 3body-render: scene extras (trees, ground cover, people) are engine-free, seeded and only made on request."""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import render_core as rc  # noqa: E402
import render_spec as rs  # noqa: E402
import vegetation as vg  # noqa: E402

DATA = rs.load_data()


@pytest.fixture
def spec(tmp_path):
    m = tmp_path / "m.3dm"
    m.write_bytes(b"x")
    return {"engine": "rhino", "model": str(m), "output": {"dir": str(tmp_path), "width": 1200, "height": 1200},
            "views": [{"name": "v", "camera": {"source": "explicit", "eye": [0, -20, 1.6], "target": [0, 0, 3],
                                               "lens": "natural-35"}}],
            "mood": "forest-mist", "extras": ["trees", "vegetation", "people"],
            "scene": {"ground_layers": ["TERRAIN"], "trees": {"species": ["pine", "eucalyptus"], "area": [-40, -40, 40, 40], "spacing_m": 6,
                                "keep_clear": ["MASSA"], "seed": 3},
                      "ground_cover": {"area": [-30, -30, 30, 10], "per_m2": 0.5, "seed": 3},
                      "people": [[2, -5]]}}


def test_scene_spec_valid(spec):
    assert rs.check(copy.deepcopy(spec)) == []


@pytest.mark.parametrize("key,extra", [("trees", "trees"), ("ground_cover", "vegetation"), ("people", "people")])
def test_scene_part_needs_its_extra(spec, key, extra):
    spec["extras"].remove(extra)
    assert any(extra in f and key in f for f in rs.check(spec))


def test_extras_need_ground_layers(spec):
    del spec["scene"]["ground_layers"]
    assert any("ground_layers" in f for f in rs.check(spec))


def test_unknown_species_refused(spec):
    spec["scene"]["trees"]["species"] = ["baobab"]
    assert any("baobab" in f for f in rs.check(spec))


def test_bad_area_refused(spec):
    spec["scene"]["trees"]["area"] = [10, 10, 0, 0]
    assert any("area" in f for f in rs.check(spec))


def test_points_respect_spacing_and_keepout():
    pts = vg.scatter([-30, -30, 30, 30], 5, keep_out=[[-5, -5, 5, 5]], seed=1)
    assert len(pts) > 40
    assert all(not (-5 <= x <= 5 and -5 <= y <= 5) for x, y in pts)
    for i, (x, y) in enumerate(pts):
        for u, v in pts[i + 1:]:
            assert (x - u) ** 2 + (y - v) ** 2 >= 25 - 1e-9


def test_scatter_is_seeded():
    assert vg.scatter([0, 0, 50, 50], 4, seed=7) == vg.scatter([0, 0, 50, 50], 4, seed=7)
    assert vg.scatter([0, 0, 50, 50], 4, seed=7) != vg.scatter([0, 0, 50, 50], 4, seed=8)


@pytest.mark.parametrize("species", ["pine", "eucalyptus", "understorey"])
def test_tree_mesh_is_valid_and_sized(species):
    parts = vg.tree(DATA["trees"][species], (0, 0, 0), seed=2)
    assert set(parts) == {"bark", "leaf"}
    h = DATA["trees"][species]["height_m"]
    for verts, faces in parts.values():
        assert faces and all(max(f) < len(verts) and len(set(f)) == len(f) for f in faces)
    top = max(v[2] for v in parts["leaf"][0])
    assert h[0] * 0.8 <= top <= h[1] * 1.2
    low_leaf = min(v[2] for v in parts["leaf"][0])
    assert low_leaf >= top * (1 - DATA["trees"][species]["crown_fraction"]) - 2


def test_ground_cover_and_person_meshes():
    verts, faces = vg.ground_cover([0, 0, 4, 4], 1.0, seed=1)
    assert len(faces) == 16 * vg.BLADES and max(v[2] for v in verts) <= 0.5
    pv, pf = vg.person((1, 2, 0))
    assert 1.6 <= max(v[2] for v in pv) <= 1.85 and pf


def test_material_for_layer_uses_longest_prefix():
    plan = {"MASSA": {"n": 1}, "MASSA::KACA": {"n": 2}, "*": {"n": 0}}
    assert rc.material_for_layer(plan, "MASSA::PENGINAPAN::Lantai")["n"] == 1
    assert rc.material_for_layer(plan, "MASSA::KACA")["n"] == 2
    assert rc.material_for_layer(plan, "MASSAGE")["n"] == 0
    assert rc.material_for_layer(plan, "JALAN")["n"] == 0


def test_generated_layers_have_materials():
    plan = rc.material_plan({"mood": "forest-mist", "materials": {}}, DATA)
    for key in ("3BODY RENDER::bark", "3BODY RENDER::leaf", "3BODY RENDER::ground_cover", "3BODY RENDER::people"):
        assert key in plan


def test_build_drops_extras_on_ground_and_counts(spec):
    meshes, made = vg.build(spec["scene"], DATA, keep_out=[[-3, -3, 3, 3]], drop=lambda x, y: 10.0)
    assert made["trees"] > 20 and made["people"] == 1 and made["ground_cover"] > 100
    layers = {m[0] for m in meshes}
    assert layers == {"3BODY RENDER::bark", "3BODY RENDER::leaf", "3BODY RENDER::ground_cover", "3BODY RENDER::people"}
    tuft = next(m for m in meshes if m[0].endswith("ground_cover"))
    assert min(v[2] for v in tuft[1]) == pytest.approx(9.97)


def test_build_skips_points_without_ground(spec):
    meshes, made = vg.build(spec["scene"], DATA, keep_out=[], drop=lambda x, y: None)
    assert meshes == [] and made == {"trees": 0, "ground_cover": 0, "people": 0}


def test_path_strip_follows_the_ground_and_has_width():
    vs, fs = vg.path_strip([[0, 0], [0, 10], [0, 20]], 2.0, lambda x, y: y * 0.1)
    assert len(vs) == 82 and len(fs) == 40
    assert {round(v[0], 2) for v in vs} == {-1.0, 1.0} and vs[-1][2] == pytest.approx(2.03)


def test_scene_path_needs_its_extra_and_two_points():
    data = rs.load_data()
    base = {"extras": ["path"], "scene": {"ground_layers": ["G"], "path": {"points": [[0, 0], [0, 5]], "width_m": 2}}}
    assert rs._scene(base, data) == []
    assert any("needs 'path' in extras" in f for f in rs._scene({**base, "extras": []}, data))
    base["scene"]["path"]["points"] = [[0, 0]]
    assert any("scene.path" in f for f in rs._scene(base, data))


def test_trees_at_plants_framing_trunks_where_asked(spec):
    spec["scene"]["trees"]["at"] = [[1, -2], [-1, -2]]
    assert rs.check(copy.deepcopy(spec)) == []
    meshes, made = vg.build(spec["scene"], DATA, keep_out=[[-3, -3, 3, 3]], drop=lambda x, y: 0.0)
    bark = [m for m in meshes if "::bark" in m[0]]
    assert any(abs(vs[0][0] - 1) < 0.5 and abs(vs[0][1] + 2) < 0.5 for _, vs, _ in bark)
    spec["scene"]["trees"]["at"] = [[1]]
    assert any("trees.at" in f for f in rs.check(spec))


def test_path_corridor_keeps_scattered_trees_off_the_path(spec):
    spec["extras"].append("path")
    spec["scene"]["path"] = {"points": [[0, -40], [0, 40]], "width_m": 2}
    meshes, _ = vg.build(spec["scene"], DATA, [], lambda x, y: 0.0)
    trunks = [vs[0] for layer, vs, _ in meshes if "::bark" in layer]
    assert trunks and all(abs(v[0]) > 1 + vg.PATH_CLEAR_M - 0.6 for v in trunks)


def test_ground_cover_height_is_set_by_the_spec(spec):
    spec["scene"]["ground_cover"]["height_m"] = [0.05, 0.15]
    assert rs.check(copy.deepcopy(spec)) == []
    meshes, _ = vg.build(spec["scene"], DATA, [], lambda x, y: 0.0)
    tuft = next(m for m in meshes if m[0].endswith("ground_cover"))
    assert max(v[2] for v in tuft[1]) <= 0.15
    spec["scene"]["ground_cover"]["height_m"] = [0.5, 0.1]
    assert any("height_m" in f for f in rs.check(spec))


def test_species_bark_preset_gets_its_own_layer_and_material(spec):
    spec["scene"]["trees"]["species"] = ["birch"]
    meshes, _ = vg.build(spec["scene"], DATA, [], lambda x, y: 0.0)
    assert {m[0] for m in meshes if "::bark" in m[0]} == {"3BODY RENDER::bark::bark-pale"}
    plan = rc.material_plan({"mood": "forest-sun", "materials": {}}, DATA)
    assert rc.material_for_layer(plan, "3BODY RENDER::bark::bark-pale") is DATA["materials"]["bark-pale"]


def test_ground_smooth_covers_terraces_and_carries_the_extras(spec):
    step = lambda x, y: 0.0 if y < 0 else 1.0  # a 1 m terrace riser along y = 0
    spec["extras"].append("ground-texture")
    spec["scene"]["ground_smooth"] = {"area": [-10, -10, 10, 10], "cell_m": 1.0, "radius_m": 2.0}
    assert rs.check(copy.deepcopy(spec)) == []
    vs, fs, z = vg.ground_smooth(spec["scene"]["ground_smooth"], step)
    assert fs and all(v[2] >= step(v[0], v[1]) - 1e-9 for v in vs)
    assert 0.0 < z(0, -1.5) < 1.0 and z(50, 50) is None
    meshes, _ = vg.build(spec["scene"], DATA, [], step)
    assert "3BODY RENDER::ground" in {m[0] for m in meshes}
    spec["extras"].remove("ground-texture")
    assert any("ground-texture" in f for f in rs.check(spec))


def test_ground_cover_stays_off_the_path(spec):
    spec["extras"].append("path")
    spec["scene"]["path"] = {"points": [[0, -30], [0, 10]], "width_m": 2}
    meshes, _ = vg.build(spec["scene"], DATA, [], lambda x, y: 0.0)
    tuft = next(m for m in meshes if m[0].endswith("ground_cover"))
    assert all(abs(v[0]) > 0.9 for v in tuft[1][::3] if -30 < v[1] < 10)


def test_instanced_species_and_people_give_points_not_meshes(spec):
    spec["scene"]["trees"]["species"] = ["pine", "eucalyptus"]
    meshes, made = vg.build(spec["scene"], DATA, [], lambda x, y: 5.0, instanced={"trees": {"pine"}, "people": True})
    trees = [i for i in made["instances"] if i["kind"] == "tree"]
    assert trees and {i["species"] for i in trees} == {"pine"}
    assert made["trees"] == len(trees) + sum(1 for m in meshes if m[0] == "3BODY RENDER::leaf")
    assert all(i["at"][2] == pytest.approx(5.0) for i in made["instances"])
    assert [i for i in made["instances"] if i["kind"] == "person"] == [{"kind": "person", "at": [2, -5, 5.0], "seed": 0}]
    assert "3BODY RENDER::people" not in {m[0] for m in meshes}
    assert len({i["seed"] for i in trees}) == len(trees)  # each tree gets its own turn and size


def test_no_instanced_keeps_the_old_counts(spec):
    _, made = vg.build(spec["scene"], DATA, [], lambda x, y: None)
    assert "instances" not in made
