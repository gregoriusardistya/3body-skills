"""V2a: cut and section styles for drawing out of Rhino (rhino-gh/scripts/drawkit.py), on the V1 fake doc.
Run: uv run --with pytest pytest -q tests/test_drawkit.py"""
import importlib

import pytest

from test_docstd import SPEC, FakeDoc

CUT = {"origin": [0, 5, 3], "normal": [0, -1, 0], "size": [8, 6], "depth": 2}
WALL = "model::wall"


class FakeDraw(FakeDoc):
    """FakeDoc plus the Rhino calls drawkit makes."""
    def __init__(self):
        super().__init__()
        self.planes, self.styles = {}, {}

    def put_clipping_plane(self, name, cut, layer):
        self.planes[name] = (layer, cut)

    def hatch_index(self, pattern, pat):
        return (pattern, pat)

    def set_section_style(self, layer, style):
        self.styles[layer] = style


def _setup(assets=None):
    ds, dk = importlib.import_module("docstd"), importlib.import_module("drawkit")
    doc = FakeDraw()
    ds.doc_setup(doc, {**SPEC, "assets": {} if assets is None else assets})
    return ds, dk, doc


def test_a_cut_setup_adds_named_plane_on_cut_layer_and_records_it():
    ds, dk, doc = _setup()
    with pytest.raises(ValueError, match="doc_setup"):
        dk.cut_setup(FakeDraw(), "detail-a", CUT)
    with pytest.raises(ValueError, match="normal"):
        dk.cut_setup(doc, "detail-a", {**CUT, "normal": [0, 0, 0]})
    assert doc.planes == {}
    dk.cut_setup(doc, "detail-a", CUT)
    dk.cut_setup(doc, "detail-a", CUT)
    assert doc.planes == {"detail-a": ("3BODY::CUT", CUT)}
    assert ds.load_spec(doc)["cuts"] == {"detail-a": CUT}


def test_b_section_styles_use_only_the_users_patterns(tmp_path):
    ds, dk, doc = _setup()
    with pytest.raises(ValueError, match=r"assets\.root.*\?"):
        dk.section_styles(doc, {WALL: {"pattern": "CONC", "pat": "beton.pat"}})
    assert doc.styles == {}
    (tmp_path / "beton.pat").write_text("*CONC\n45, 0,0, 0,.125\n")
    ds, dk, doc = _setup({"root": str(tmp_path), "pat": ["beton.pat"]})
    for bad in ({"pattern": "Hatch1"}, {"pattern": "X", "pat": "other.pat"}):   # no file; not listed
        with pytest.raises(ValueError, match="pat"):
            dk.section_styles(doc, {WALL: bad})
    dk.section_styles(doc, {WALL: {"pattern": "CONC", "pat": "beton.pat", "scale": 0.2}})
    assert doc.styles[WALL]["hatch"] == ("CONC", str(tmp_path.resolve() / "beton.pat"))
    assert doc.styles[WALL]["scale"] == 0.2
    assert ds.load_spec(doc)["section_styles"][WALL]["pattern"] == "CONC"
    ds, dk, doc = _setup({"root": "builtin"})                 # the user's choice of Rhino's own
    dk.section_styles(doc, {WALL: {"pattern": "Hatch1"}})
    assert doc.styles[WALL]["hatch"] == ("Hatch1", None)
