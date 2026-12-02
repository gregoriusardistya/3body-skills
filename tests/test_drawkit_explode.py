"""R5b-fix: exploded parts come from Rhino bounding boxes (no overlap, each id once) and design alternatives are refused."""
import importlib
import itertools
import random

import pytest

from test_drawkit_axo import AXO, EXPL, WALL, _setup


def _x():
    return importlib.import_module("drawkit_explode")


def _moved(box, axis, off):
    lo, hi = list(box[0]), list(box[1])
    lo["xyz".index(axis)] += off
    hi["xyz".index(axis)] += off
    return lo, hi


def test_auto_offsets_leave_no_two_moved_boxes_intersecting_and_keep_the_lowest_part_in_place():
    x, rnd = _x(), random.Random(7)
    for _ in range(50):
        boxes = []
        for _ in range(6):
            lo = [rnd.uniform(0, 50) for _ in range(3)]
            boxes.append((lo, [v + rnd.uniform(0.1, 20) for v in lo]))
        for axis in "xyz":
            off = x.offsets(boxes, axis, gap=2.0)
            moved = [_moved(b, axis, o) for b, o in zip(boxes, off)]
            assert not any(x.overlap(a, b) for a, b in itertools.combinations(moved, 2))
            assert off[min(range(6), key=lambda i: boxes[i][0]["xyz".index(axis)])] == 0
            assert min(off) >= 0


def test_overlap_is_a_three_axis_test_and_touching_boxes_do_not_overlap():
    x = _x()
    assert x.overlap(([0, 0, 0], [2, 2, 2]), ([1, 1, 1], [3, 3, 3]))
    assert not x.overlap(([0, 0, 0], [2, 2, 2]), ([2, 0, 0], [3, 3, 3]))
    assert not x.overlap(([0, 0, 0], [2, 2, 2]), ([5, 0, 0], [6, 2, 2]))


def test_every_rhino_id_goes_to_exactly_one_group_and_the_catch_all_takes_the_rest():
    x = _x()
    items = [("a", "L", "kaca"), ("b", "L", "dinding"), ("c", "L", "salib"), ("a", "L2", "kaca"), ("d", "L", None)]
    groups = [{"layers": ["L", "L2"], "names": ["kaca"]}, {"layers": ["L"], "names": ["kaca", "dinding"]},
              {"layers": ["L"]}]
    placed = x.assign(items, groups)
    assert placed == {"a": 0, "b": 1, "c": 2, "d": 2}                    # first match wins; "a" is not drawn twice
    assert sorted(placed) == sorted({i for i, _, _ in items})


def test_layers_that_hold_the_same_geometry_are_refused_as_design_alternatives():
    x = _x()
    key = lambda n: ("Brep", (0, 0, 0, 10 + n, 5, 5), "dinding altar")        # noqa: E731
    shared = {key(n) for n in range(8)}
    sigs = {"ALT::A": shared | {("Mesh", (1, 1, 1, 2, 2, 2), "a")}, "ALT::B": shared | {("Mesh", (9, 9, 9, 8, 8, 8), "b")},
            "OTHER": {("Brep", (50, 50, 50, 60, 60, 60), "x")}}
    assert x.clones(sigs) == [("ALT::A", "ALT::B")]
    assert x.clones({"ALT::A": sigs["ALT::A"], "OTHER": sigs["OTHER"]}) == []


def test_explode_spec_accepts_auto_offsets_with_a_gap_and_name_filters():
    ds, dk, doc = _setup()
    spec = {"axis": "x", "gap": 2000, "groups": [{"layers": [WALL], "names": ["kaca"], "offset": "auto"},
                                                 {"layers": [WALL], "offset": "auto"}]}
    dk.cut_setup(doc, "ex", {**EXPL, "explode": spec})
    for bad, match in [({**spec, "gap": None}, "gap"), ({**spec, "gap": -1}, "gap"),
                       ({**spec, "groups": [{"layers": [WALL], "names": "kaca", "offset": "auto"}]}, "names"),
                       ({**spec, "groups": [{"layers": [WALL], "offset": "auto"}, {"layers": [WALL], "offset": 3}]},
                        "auto")]:
        with pytest.raises(ValueError, match=match):
            dk.cut_setup(doc, "bad", {**EXPL, "explode": bad})
