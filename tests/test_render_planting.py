import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/3body-render/scripts"))
import planting as pl  # noqa: E402

P = [{"layer": "Land::Trees", "at": [0, 0, 1], "height": 6.0},
     {"layer": "Land::Grass", "at": [5, 5, 0], "height": 0.5},
     {"layer": "Other", "at": [9, 9, 0], "height": 1.0}]


def test_match_by_longest_glob_and_skip_unmapped():
    rules = {"Land::*": {"ids": ["a"]}, "Land::Grass": {"ids": ["g"]}}
    out = pl.plan(P, rules)
    assert sorted((i["id"], i["at"][0]) for i in out) == [("a", 0), ("g", 5)]


def test_per_spread_and_height_scale_are_seeded():
    rules = {"Land::Grass": {"ids": ["g", "h"], "per": 5, "spread_m": 1.0, "height_scale": 2.0}}
    a, b = pl.plan(P, rules, seed=3), pl.plan(P, rules, seed=3)
    assert a == b and len(a) == 5
    assert all(abs(i["at"][0] - 5) <= 1 and abs(i["at"][1] - 5) <= 1 for i in a)
    assert all(0.7 <= i["height"] <= 1.3 for i in a)


def test_max_height_caps_and_near_eye_clearance():
    rules = {"Land::*": {"ids": ["a"], "max_height_m": 3}}
    out = pl.plan(P, rules, keep_clear=((5, 5), (40, 40), 1.0))
    assert [i["height"] <= 3 for i in out] == [True]  # the plant at (5, 5) is left out


def test_tall_tree_in_sight_corridor_is_left_out():
    assert pl.blocks_view(10, 0.5, 8.0, (0, 0), (50, 0), 2.0)
    assert not pl.blocks_view(10, 0.5, 1.0, (0, 0), (50, 0), 2.0)  # low planting stays
    assert not pl.blocks_view(45, 0.5, 8.0, (0, 0), (50, 0), 2.0)  # beside the subject stays


def test_grid_points_fill_the_area_by_density_and_are_seeded():
    a = pl.grid_points([0, 0, 10, 20], 0.5, seed=1)
    assert a == pl.grid_points([0, 0, 10, 20], 0.5, seed=1)
    assert 80 <= len(a) <= 120 and all(0 <= x <= 10 and 0 <= y <= 20 for x, y in a)


def test_grid_points_cap():
    assert len(pl.grid_points([0, 0, 1000, 1000], 10, seed=1)) <= pl.MAX_SCATTER


def test_one_variant_per_plant_no_lods_no_loose_parts():
    names = ["pine_a_LOD0", "pine_a_LOD1", "pine_b_LOD1", "pine_branch_a", "pine_needle_b", "pine_dead_x",
             "grass_c", "grass_c_geo", "tree_geometry_nodes"]
    assert pl.pick_variants(names) == ["grass_c", "pine_a_LOD0", "pine_b_LOD1"]


def test_pick_variants_keeps_a_single_plain_object():
    assert pl.pick_variants(["Grass Molinia"]) == ["Grass Molinia"]


def test_lod_pairs_give_the_most_and_the_least_detailed_object_of_each_variant():
    names = ["pine_a_LOD0", "pine_a_LOD1", "pine_a_LOD2", "pine_b_LOD1", "pine_trunk_a", "pine_trunk_LOD0", "grass_c"]
    assert pl.lod_pairs(names) == [("grass_c", "grass_c"), ("pine_a_LOD0", "pine_a_LOD2"), ("pine_b_LOD1", "pine_b_LOD1")]


def test_a_removed_placement_does_not_move_the_other_plants():
    rules = {"Land::*": {"ids": ["g", "h"], "per": 3, "spread_m": 1.0}}
    assert all(i in pl.plan(P, rules, seed=4) for i in pl.plan(P[1:], rules, seed=4))


def test_far_is_measured_from_the_nearest_camera():
    inst = [{"at": [30, 0, 0]}, {"at": [90, 0, 0]}, {"at": [190, 0, 0]}]
    pl.mark_far(inst, [((0, 0), (100, 0), None), ((200, 0), (100, 0), None)], 40)
    assert [i["far"] for i in inst] == [False, True, False]


def test_a_plant_outside_the_picture_needs_no_detail_unless_it_is_close():
    inst = [{"at": [30, 0, 0]}, {"at": [0, 30, 0]}, {"at": [0, 6, 0]}, {"at": [-30, 0, 0], "height": 8}]
    pl.mark_far(inst, [((0, 0), (100, 0), 40)], 40)
    assert [i["far"] for i in inst] == [False, True, False, True]


def test_plan_tags_model_source_and_can_preserve_flanking_trees():
    pts = [{"layer": "Land::Trees", "at": [10, 0.5, 0], "height": 8.0},
           {"layer": "Land::Trees", "at": [0.5, 0, 0], "height": 8.0}]
    rules = {"Land::*": {"ids": ["pine"]}}
    kept = pl.plan(pts, rules, keep_clear=((0, 0), (50, 0), 2.0), keep_model_view=True)
    assert len(kept) == 1 and kept[0]["at"][:2] == [10, 0.5] and kept[0]["source"] == "model"
