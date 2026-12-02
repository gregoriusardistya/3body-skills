"""R5c: perspective is a view type of the same drawkit path; one design alternative per view; no scale in the handoff."""
import copy
import importlib
import json

import pytest

from test_drawkit import WALL
from test_drawkit_axo import AxoDraw, _setup as _axo_setup

CAM = {"location": [2, 1], "target": [2, 9], "lens_mm": 24}
PERSP = {"type": "perspective", "camera": CAM}
ALTS = ["A Celah Cahaya", "B Bilah Lipatan", "C Mawar Segitiga"]


def _setup(**kw):
    ds, dk, doc = _axo_setup({"root": "builtin"})
    spec = ds.load_spec(doc)
    spec.update(kw)
    ds.store_spec(doc, spec)
    doc.lines = [{"kind": "edge", "curve": "rim", "source": "w1", "layer": WALL, "depth": 2, "silhouette": True, "object": "id-w1"},
                 {"kind": "edge", "curve": "near", "source": "w1", "layer": WALL, "depth": 5, "object": "id-w1"},
                 {"kind": "edge", "curve": "mid", "source": "w1", "layer": WALL, "depth": 8, "object": "id-w1"},
                 {"kind": "edge", "curve": "far", "source": "w1", "layer": WALL, "depth": 20, "object": "id-w1"}]
    doc.named = {"Altar": {"location": [0, 0, 1.6], "target": [0, 10, 1.6], "lens_mm": 28}}
    doc.named_view_camera = lambda name: doc.named[name]
    return ds, dk, doc


def _std():
    return json.loads(importlib.import_module("docstd").STANDARD.read_text(encoding="utf-8"))


def test_standard_holds_the_perspective_rules_as_data():
    std = _std()
    assert std["view_types"]["perspective"]["no_scale"] is True and std["view_types"]["perspective"]["cut"] is False
    p = std["perspective"]
    assert p["eye_height_mm"] == 1600 and p["lens_mm"] > 0 and p["bands_of_target_distance"]["near"] < p["bands_of_target_distance"]["mid"]
    assert p["pens_mm"]["silhouette"] > p["pens_mm"]["near"] > p["pens_mm"]["mid"] > p["pens_mm"]["far"]
    assert std["alternative_default"] == "A Celah Cahaya"


def test_camera_from_spec_gets_eye_height_and_a_window_from_the_lens():
    ds, dk, doc = _setup()
    dk.cut_setup(doc, "int", PERSP)
    plane = doc.planes["int"][1]
    assert plane["camera"]["location"] == [2, 1, 1.6] and plane["camera"]["target"] == [2, 9, 1.6]   # model units are metres
    assert plane["normal"] == [0, -8, 0]                                          # from the target to the viewer
    assert plane["size"] == [pytest.approx(8 * 36 / 24), pytest.approx(8 * 24 / 24)]  # 36 x 24 mm frame at the target
    assert plane["depth"] > 8


def test_camera_from_a_named_rhino_view_and_a_bad_camera():
    ds, dk, doc = _setup()
    dk.cut_setup(doc, "alt", {"type": "perspective", "camera": {"named_view": "Altar"}})
    assert doc.planes["alt"][1]["camera"]["lens_mm"] == 28
    for bad in ({}, {"location": [0, 0], "target": [0, 0]}, {"location": [0, 0], "target": [0, 1], "lens_mm": 0}):
        with pytest.raises(ValueError, match="camera"):
            dk.cut_setup(doc, "x", {"type": "perspective", "camera": bad})


def test_line_weight_follows_the_distance_band_and_there_is_no_cut_or_hatch():
    ds, dk, doc = _setup()
    dk.cut_setup(doc, "int", PERSP)
    result = dk.cut_to_2d(doc, "int", [WALL], scale=None)
    base, pens = "3BODY::2D::int::", _std()["perspective"]["pens_mm"]
    assert doc.drawn[base + "silhouette"] == ["rim"] and doc.drawn[base + "near"] == ["near"]
    assert doc.drawn[base + "mid"] == ["mid"] and doc.drawn[base + "far"] == ["far"]
    assert [doc.layers[base + k]["width"] for k in ("silhouette", "near", "mid", "far")] == [pens[k] for k in ("silhouette", "near", "mid", "far")]
    assert result["hatch"] == 0 if "hatch" in result else True
    assert ds.load_spec(doc).get("line_scales", {}).get("int") is None


def test_layout_title_has_no_scale():
    ds, dk, doc = _setup()
    dk.cut_setup(doc, "int", PERSP)
    dk.cut_to_2d(doc, "int", [WALL])
    sheet = dk.layout_pdf(doc, "int", "iso5457", "p.pdf", unit_mm=1000)
    assert sheet["label"] == "INT" and "1:" not in sheet["label"] and sheet["perspective"] is True


def test_one_design_alternative_per_view():
    ds, dk, doc = _setup(alternatives=ALTS)
    dk.cut_setup(doc, "int", PERSP)
    mixed = ["3BODY::MODEL::A Celah Cahaya::wall", "3BODY::MODEL::B Bilah Lipatan::wall"]
    with pytest.raises(ValueError, match="mixed alternatives.*A Celah Cahaya.*B Bilah Lipatan"):
        dk.cut_to_2d(doc, "int", mixed)
    with pytest.raises(ValueError, match="alternative 'A Celah Cahaya'.*C Mawar Segitiga"):
        dk.cut_to_2d(doc, "int", ["3BODY::MODEL::C Mawar Segitiga::wall"])      # default is A
    dk.cut_to_2d(doc, "int", ["3BODY::MODEL::A Celah Cahaya::wall", "3BODY::MODEL::shared"])
    dk.cut_setup(doc, "ext", {**PERSP, "alternative": "C Mawar Segitiga"})
    dk.cut_to_2d(doc, "ext", ["3BODY::MODEL::C Mawar Segitiga::wall"])
    with pytest.raises(ValueError, match="unknown alternative"):
        dk.cut_setup(doc, "bad", {**PERSP, "alternative": "Z"})


def test_handoff_accepts_no_scale_only_for_perspective(tmp_path):
    ho = importlib.import_module("handoff")
    for n in ("s.pdf", "t.af"):
        (tmp_path / n).write_bytes(b"x")
    spec = {"assets": {"root": str(tmp_path), "template": str(tmp_path / "t.af"), "frame": "K"}}
    anchors = {"view": "int", "scale": None, "view_type": "perspective", "sheet_mm": [420, 297],
               "bbox_mm": [20, 20, 400, 280], "anchors": []}
    h = ho.build(copy.deepcopy(anchors), tmp_path / "s.pdf", spec)
    assert ho.check(h) == [] and h["scale"] is None and h["view_type"] == "perspective"
    assert any("scale" in f for f in ho.check({**h, "scale": 50}))               # perspective has none
    assert any("scale" in f for f in ho.check({**h, "view_type": "elevation"}))  # others need one
    assert any("scale" in f for f in ho.check({k: v for k, v in {**h, "view_type": "plan"}.items() if k != "scale"}))


def test_perspective_never_draws_the_hidden_class_even_when_the_cut_asks_for_it():
    ds, dk, doc = _setup()
    doc.lines.append({"kind": "edge", "curve": "behind", "source": "w1", "layer": WALL, "depth": 9, "hidden": True, "object": "id-w1"})
    dk.cut_setup(doc, "int", {**PERSP, "hidden": True})
    dk.cut_to_2d(doc, "int", [WALL], scale=None)
    assert "behind" not in sum(doc.drawn.values(), []) and not any(k.endswith("::hidden") for k in doc.drawn)


def test_mesh_edges_take_the_heavy_pen_only_on_true_outlines():
    """R5d: every mesh triangle edge is Crease or Boundary; heavy pens on them filled axo views black."""
    persp = importlib.import_module("drawkit_persp")
    rh = importlib.import_module("drawkit_rhino")
    for projecting in ("Projecting", "TangentProjects"):
        assert projecting in persp.silhouette_types(rh.SILHOUETTE, rh.OUTLINE, persp_view=False, mesh=True)
    for soft in ("Crease", "Boundary"):
        assert soft not in persp.silhouette_types(rh.SILHOUETTE, rh.OUTLINE, persp_view=False, mesh=True)
        assert soft in persp.silhouette_types(rh.SILHOUETTE, rh.OUTLINE, persp_view=False, mesh=False)   # solids keep them
    assert persp.silhouette_types(rh.SILHOUETTE, rh.OUTLINE, persp_view=True, mesh=False) == rh.OUTLINE
