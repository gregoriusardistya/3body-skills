"""R5b: axonometric and exploded are view types of the same drawkit path, set by spec data."""
import importlib
import json
import math

import pytest

from test_drawkit import WALL, FakeDraw, _setup as _base_setup

AXO = {"type": "axonometric", "preset": "iso-30-30", "origin": [4, 5, 3], "size": [12, 9], "depth": 40, "beyond": 20}
EXPL = {**AXO, "type": "exploded", "explode": {"axis": "z", "groups": [
    {"layers": [WALL], "offset": 3.0}, {"layers": ["model::roof"], "offset": 6.0}]}}


class AxoDraw(FakeDraw):
    """FakeDraw plus the two ports R5b adds: explode (temporary copies) and discard_temp."""
    def __init__(self):
        super().__init__()
        self.asked, self.temp, self.dropped, self.links = [], [], 0, []
        self.lines = [{"kind": "edge", "curve": "near", "source": "w1", "layer": WALL, "depth": 1, "object": "id-w1"},
                      {"kind": "edge", "curve": "rim", "source": "w1", "layer": WALL, "depth": 2, "silhouette": True,
                       "object": "id-w1"},
                      {"kind": "edge", "curve": "far", "source": "w1", "layer": WALL, "depth": 30, "object": "id-w1"},
                      {"kind": "cut", "curve": "clipline", "source": "w1", "layer": WALL, "object": "id-w1"}]

    def explode(self, groups, axis, gap=None):
        self.temp = [f"3BODY::TEMP::{i}" for i, _ in enumerate(groups)]
        return self.temp

    def discard_temp(self):
        self.dropped += 1

    def section(self, layers, cut):
        self.asked.append((list(layers), cut))
        links = [{"kind": "link", "curve": "link-w", "source": "w1", "layer": WALL, "object": "id-w1"}] if self.temp else []
        if getattr(self, "boom", False):
            raise RuntimeError("Rhino failed")
        return self.lines + links


def _setup(assets=None):
    ds, dk, _ = _base_setup(assets)
    doc = AxoDraw()
    ds.doc_setup(doc, {**json.loads(json.dumps(__import__("test_docstd").SPEC)), "assets": assets or {}})
    return ds, dk, doc


def test_standard_holds_camera_presets_and_the_two_view_types():
    ds = importlib.import_module("docstd")
    std = json.loads(ds.STANDARD.read_text(encoding="utf-8"))
    assert std["axo_presets"]["iso-30-30"] == {"azimuth": 30, "elevation": 30}
    assert std["axo_presets"]["iso-45-45"] == {"azimuth": 45, "elevation": 45}
    types = std["view_types"]
    assert types["axonometric"]["cut"] is False and types["axonometric"]["silhouette"] is True
    assert types["exploded"]["explode"] is True and types["exploded"]["cut"] is False


def test_camera_normal_comes_from_the_preset_or_from_angles():
    ds, dk, doc = _setup()
    dk.cut_setup(doc, "axo", AXO)
    n = doc.planes["axo"][1]["normal"]
    a, e = math.radians(30), math.radians(30)
    assert n == [pytest.approx(math.sin(a) * math.cos(e)), pytest.approx(-math.cos(a) * math.cos(e)),
                 pytest.approx(math.sin(e))]
    dk.cut_setup(doc, "axo2", {k: v for k, v in AXO.items() if k != "preset"} | {"azimuth": 0, "elevation": 90})
    assert doc.planes["axo2"][1]["normal"] == [pytest.approx(0), pytest.approx(0), pytest.approx(1)]
    with pytest.raises(ValueError, match="unknown camera preset 'iso-9-9'.*iso-30-30.*iso-45-45"):
        dk.cut_setup(doc, "x", {**AXO, "preset": "iso-9-9"})
    with pytest.raises(ValueError, match="preset or azimuth and elevation"):
        dk.cut_setup(doc, "x", {k: v for k, v in AXO.items() if k != "preset"})
    assert ds.load_spec(doc)["cuts"]["axo"]["type"] == "axonometric"


def test_axonometric_has_visible_beyond_and_silhouette_but_no_cut_or_hatch():
    ds, dk, doc = _setup({"root": "builtin"})
    dk.cut_setup(doc, "axo", AXO)
    dk.section_styles(doc, {WALL: {"pattern": "Hatch1"}})
    result = dk.cut_to_2d(doc, "axo", [WALL])
    base = "3BODY::2D::axo::"
    assert doc.drawn[base + "silhouette"] == ["rim"] and doc.drawn[base + "beyond"] == ["far"]
    assert doc.drawn[base + "visible"] == ["near"] and result["cut"] == 0 and result["hatch"] == 0
    assert "link" not in result and base + "link" not in doc.drawn
    assert doc.layers[base + "silhouette"] == doc.layers[base + "cut"]            # the heaviest pen of the scale


def test_cutaway_clip_plane_reaches_the_port_and_draws_its_outline_as_cut_class_without_hatch():
    ds, dk, doc = _setup({"root": "builtin"})
    clip = {"origin": [4, 5, 4], "normal": [0, 0, 1]}
    dk.cut_setup(doc, "axo", {**AXO, "clip": clip})
    dk.section_styles(doc, {WALL: {"pattern": "Hatch1"}})
    result = dk.cut_to_2d(doc, "axo", [WALL])
    assert doc.asked[0][1]["clip"] == clip and result["cut"] == 1 and result["hatch"] == 0
    assert doc.drawn["3BODY::2D::axo::cut"] == ["clipline"]
    with pytest.raises(ValueError, match="clip"):
        dk.cut_setup(doc, "bad", {**AXO, "clip": {"origin": [0, 0, 0], "normal": [0, 0, 0]}})


def test_exploded_moves_only_temporary_copies_and_draws_thin_dashed_links_with_the_rhino_id():
    ds, dk, doc = _setup({"root": "builtin"})
    dk.cut_setup(doc, "ex", EXPL)
    result = dk.cut_to_2d(doc, "ex", ["3BODY::MODEL"])
    base = "3BODY::2D::ex::"
    assert doc.asked[0][0] == ["3BODY::TEMP::0", "3BODY::TEMP::1"]                # never the original layers
    assert doc.dropped == 1 and result["link"] == 1 and doc.drawn[base + "link"] == ["link-w"]
    assert doc.tags["link-w"] == "id-w1"                                          # the link keeps the part's Rhino id
    assert doc.layers[base + "link"] == doc.layers[base + "hatch"]               # the thinnest pen
    assert doc.dashed[base + "link"] == [2.0, 1.0]


def test_exploded_temporary_copies_are_discarded_when_the_section_fails():
    ds, dk, doc = _setup({"root": "builtin"})
    dk.cut_setup(doc, "ex", EXPL)
    doc.boom = True
    with pytest.raises(RuntimeError):
        dk.cut_to_2d(doc, "ex", ["3BODY::MODEL"])
    assert doc.dropped == 1


@pytest.mark.parametrize("bad, match", [
    ({"axis": "w", "groups": [{"layers": [WALL], "offset": 1}]}, "axis"),
    ({"axis": "z", "groups": []}, "groups"),
    ({"axis": "z", "groups": [{"layers": [], "offset": 1}]}, "layers"),
    ({"axis": "z", "groups": [{"layers": [WALL]}]}, "offset"),
])
def test_exploded_spec_is_checked(bad, match):
    ds, dk, doc = _setup()
    with pytest.raises(ValueError, match=match):
        dk.cut_setup(doc, "ex", {**EXPL, "explode": bad})


def test_an_explode_group_with_offset_zero_stays_in_place_and_is_legal():
    ds, dk, doc = _setup()
    dk.cut_setup(doc, "ex", {**EXPL, "explode": {"axis": "z", "groups": [{"layers": [WALL], "offset": 0}]}})
