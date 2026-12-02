"""R3: handoff.json is built from Rhino anchors and the checker refuses anything not from Rhino."""
import copy
import importlib

import pytest

ANCHORS = {"view": "detail-a", "scale": 50, "sheet_mm": [594, 420], "bbox_mm": [10, 20, 300, 400],
           "anchors": [{"id": "a1", "layer": "L", "material": "teak", "point_mm": [100, 200], "text": "Kisi"}],
           "panels": [{"id": "cut:detail-a-A", "box": [400, 300, 500, 400], "scale": 10, "tag": "A"}],
           "zones": [{"id": "h1", "material": "teak", "outline_mm": [[0, 0], [5, 0], [5, 5]]}],
           "ground": {"id": "f", "points_mm": [[10, 50], [300, 50]]}, "hatches": 1, "panels_expected": 1}


@pytest.fixture
def files(tmp_path):
    for n in ("s.pdf", "t.af"):
        (tmp_path / n).write_bytes(b"x")
    spec = {"assets": {"root": str(tmp_path), "template": str(tmp_path / "t.af"), "frame": "Kop"}}
    return tmp_path, spec


def _build(files):
    ho = importlib.import_module("handoff")
    return ho, ho.build(copy.deepcopy(ANCHORS), files[0] / "s.pdf", files[1])


def test_built_handoff_passes_and_counts(files):
    ho, h = _build(files)
    assert ho.check(h) == [] and (len(h["callouts"]), len(h["zones"]), len(h["panels"])) == (1, 1, 1)
    assert h["extras"] == [] and h["ground_line"]["rhino_id"] == "f"


@pytest.mark.parametrize("edit,match", [
    (lambda h: h["callouts"][0].update(rhino_id=""), "no Rhino id"),
    (lambda h: h["zones"][0].update(source="affinity"), "no Rhino id"),
    (lambda h: h["zones"][0].update(material="marble"), "marble"),
    (lambda h: h["callouts"][0].update(anchor_mm=[900, 5]), "off the sheet"),
    (lambda h: h["extras"].append("trees"), "trees"),
    (lambda h: h["assets"].update(template="nope.af"), "assets.template"),
    (lambda h: h.update(pdf="gone.pdf"), "pdf"),
    (lambda h: h.update(zones=[]), "0 zones"),
    (lambda h: h.update(panels=[]), "panels"),
    (lambda h: h.update(drawing_bbox_mm=[0, 0, 594, 420]), "whole sheet"),
    (lambda h: h["zones"][0].update(outline_mm=[[0, 0], [900, 5]]), "off the sheet"),
    (lambda h: h["ground_line"].update(points_mm=[[0, 50], [900, 50]]), "off the sheet"),
])
def test_checker_refuses(files, edit, match):
    ho, h = _build(files)
    edit(h)
    assert any(match in f for f in ho.check(h))


def test_requested_extra_is_allowed(files):
    ho, h = _build(files)
    h["extras"] = ["trees"]
    assert ho.check(h, requested=["trees"]) == []
