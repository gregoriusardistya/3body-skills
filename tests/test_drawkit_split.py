"""R5a: the drawkit split changes no output. Golden = what the unsplit drawkit.py wrote for the R1/R2 fixtures.
Make the golden again only from a known good drawkit: UPDATE_GOLDEN=1 pytest tests/test_drawkit_split.py"""
import json
import os
from pathlib import Path

from test_drawkit import CUT, WALL, _setup
from test_notate import NOTES, _run

GOLDEN = Path(__file__).parent / "golden" / "drawkit_r2.json"


def _plain(doc):
    return json.loads(json.dumps({"drawn": doc.drawn, "pages": doc.pages, "dashed": doc.dashed,
                                  "styles": doc.styles, "spec": doc.text}, default=str, sort_keys=True))


def scenario():
    ds, dk, doc = _setup({"root": "builtin"})
    doc.lines += [{"kind": "edge", "curve": "near", "source": "w1", "layer": WALL, "depth": 0.5},
                  {"kind": "edge", "curve": "far", "source": "w1", "layer": WALL, "depth": 1.5},
                  {"kind": "edge", "curve": "h1", "source": "w1", "layer": WALL, "depth": 1.0, "hidden": True}]
    doc.lines[1]["depth"] = 0.2
    dk.cut_setup(doc, "detail-a", {**CUT, "beyond": 1.0, "hidden": True})
    dk.section_styles(doc, {WALL: {"pattern": "Hatch1"}})
    result = dk.cut_to_2d(doc, "detail-a", [WALL, "model::roof"], scale=50)
    sheet = dk.layout_pdf(doc, "detail-a", "iso5457", "a.pdf", unit_mm=1000)
    r1 = {"result": result, "sheet": sheet, **_plain(doc)}
    nt, ndoc, run = _run({**NOTES, "details": [{"id": "1", "size": [0.8, 0.6], "center": [2, 0, 3], "scale": 20}]})
    return {"r1": r1, "r2_sheet": run(), "r2": _plain(ndoc)}


def test_split_drawkit_writes_the_same_output_as_before(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    got = json.loads(json.dumps(scenario(), default=str, sort_keys=True))
    if os.environ.get("UPDATE_GOLDEN"):
        GOLDEN.write_text(json.dumps(got, indent=1, sort_keys=True), encoding="utf-8")
    assert got == json.loads(GOLDEN.read_text(encoding="utf-8"))
