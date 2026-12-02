"""R5a: plan (denah) and elevation (tampak) are view types of the same drawkit path, set by spec data."""
import importlib
import json

import pytest

from test_drawkit import CUT, WALL, _setup

PLAN = {"type": "plan", "origin": [0, 5], "level": 3.0, "size": [8, 6], "depth": 3, "beyond": 1.0}
ELEV = {"type": "elevation", "origin": [0, 5, 3], "normal": [0, -1, 0], "size": [8, 6], "depth": 4, "beyond": 1.0}
FACE = "model::roof"


def _lines(doc):
    doc.lines[1]["depth"] = 0.2                                     # the fixture's own edge
    doc.lines += [{"kind": "edge", "curve": "near", "source": "w1", "layer": WALL, "depth": 0.5},
                  {"kind": "edge", "curve": "far", "source": "w1", "layer": WALL, "depth": 2.0}]


def test_standard_holds_the_view_type_data():
    ds = importlib.import_module("docstd")
    types = json.loads(ds.STANDARD.read_text(encoding="utf-8"))["view_types"]
    assert types["plan"]["cut"] is True and types["plan"]["cut_height_mm"] > 0 and types["plan"]["normal"] == [0, 0, 1]
    assert types["elevation"]["cut"] is False and types["section"]["cut"] is True


def test_plan_cut_sits_at_level_plus_standard_cut_height_and_looks_down():
    ds, dk, doc = _setup()
    dk.cut_setup(doc, "plan-1", PLAN)
    dk.cut_setup(doc, "plan-1", PLAN)                                  # again: the height is not added twice
    layer, plane = doc.planes["plan-1"]
    assert plane["origin"] == [0, 5, pytest.approx(3.0 + 1.2)] and plane["normal"] == [0, 0, 1]
    assert plane["level"] == 3.0 and ds.load_spec(doc)["cuts"]["plan-1"] == plane
    with pytest.raises(ValueError, match="level"):
        dk.cut_setup(doc, "plan-2", {k: v for k, v in PLAN.items() if k != "level"})
    with pytest.raises(ValueError, match="unknown view type 'roof'.*elevation.*plan.*section"):
        dk.cut_setup(doc, "x", {**CUT, "type": "roof"})


def test_plan_has_the_section_line_classes_and_hatches():
    ds, dk, doc = _setup({"root": "builtin"})
    _lines(doc)
    dk.cut_setup(doc, "plan-1", PLAN)
    dk.section_styles(doc, {WALL: {"pattern": "Hatch1"}})
    result = dk.cut_to_2d(doc, "plan-1", [WALL, FACE])
    assert result["cut"] == 2 and result["hatch"] == 1 and result["beyond"] == 1 and result["visible"] >= 2


def test_elevation_draws_no_cut_and_no_hatch_only_visible_and_beyond():
    ds, dk, doc = _setup({"root": "builtin"})
    _lines(doc)
    dk.cut_setup(doc, "front", ELEV)
    dk.section_styles(doc, {WALL: {"pattern": "Hatch1"}})
    result = dk.cut_to_2d(doc, "front", [WALL, FACE])
    base = "3BODY::2D::front::"
    assert result["cut"] == 0 and result["hatch"] == 0 and doc.drawn[base + "cut"] == []
    assert doc.drawn[base + "hatch"] == [] and doc.drawn[base + "beyond"] == ["far"]
    assert "near" in doc.drawn[base + "visible"] and result["unstyled"] == []


def test_plan_and_elevation_go_through_the_same_layout_and_notation(tmp_path):
    ds, dk, doc = _setup({"root": "builtin"})
    nt = importlib.import_module("notate")
    ds.store_spec(doc, {**ds.load_spec(doc), "style": {"font": "Arial"}, "notation": {
        "plan-1": {"title": "Denah"}, "front": {"title": "Tampak depan", "levels": [{"z": 3.0}]}}})
    doc.objects = lambda layers, cut: []
    dk.cut_setup(doc, "plan-1", PLAN)
    dk.cut_setup(doc, "front", ELEV)
    for view in ("plan-1", "front"):
        sheet = nt.annotated_pdf(doc, view, "iso5457", tmp_path / f"{view}.pdf", [WALL], scale=50, unit_mm=1000)
        texts = {i["text"] for i in sheet["items"] if i["kind"] == "text"}
        assert any("SKALA 1:50" in t for t in texts) and all(i["source"] for i in sheet["items"])
    assert "+3.00" in texts and len(doc.pages) == 2


def test_hidden_lines_are_drawn_only_when_the_cut_asks_for_them():
    for asked in (False, True):
        ds, dk, doc = _setup({"root": "builtin"})
        _lines(doc)
        doc.lines.append({"kind": "edge", "curve": "behind", "source": "w1", "layer": WALL, "depth": 1.0, "hidden": True})
        dk.cut_setup(doc, "front", {**ELEV, "hidden": asked})
        result = dk.cut_to_2d(doc, "front", [WALL])
        assert result["hidden"] == (1 if asked else 0)
