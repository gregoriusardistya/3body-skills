"""V2: section drawing out of Rhino (rhino-gh/scripts/drawkit.py), on the V1 fake doc.
Run: uv run --with pytest pytest -q tests/test_drawkit.py"""
import importlib

import pytest

from test_docstd import SPEC, STANDARD, FakeDoc

CUT = {"origin": [0, 5, 3], "normal": [0, -1, 0], "size": [8, 6], "depth": 2}
WALL = "model::wall"


class FakeDraw(FakeDoc):
    """FakeDoc plus the Rhino calls drawkit makes."""
    def __init__(self):
        super().__init__()
        self.planes, self.styles, self.drawn, self.pages = {}, {}, {}, []

    def put_clipping_plane(self, name, cut, layer):
        self.planes[name] = (layer, cut)

    def hatch_index(self, pattern, pat):
        return (pattern, pat)

    def set_section_style(self, layer, style):
        self.styles[layer] = style

    def section_style(self, layer):
        return self.styles.get(layer)

    def section(self, layers, cut):
        return [{"kind": "cut", "curve": "loop", "source": "w1", "layer": WALL},
                {"kind": "edge", "curve": "line", "source": "w1", "layer": WALL},
                {"kind": "cut", "curve": "bare", "source": "r1", "layer": "model::roof"}]

    def hatches(self, curves, style):
        return [("hatch", style["hatch"], *curves)]

    def replace(self, path, items):
        self.drawn[path] = items

    def layout(self, sheet):
        self.pages.append(sheet)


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


def test_c_cut_to_2d_draws_on_the_view_layer_with_print_widths():
    ds, dk, doc = _setup({"root": "builtin"})
    dk.cut_setup(doc, "detail-a", CUT)
    dk.section_styles(doc, {WALL: {"pattern": "Hatch1"}})
    result = dk.cut_to_2d(doc, "detail-a", [WALL, "model::roof"])
    base = "3BODY::2D::detail-a"
    assert doc.drawn == {base + "::cut": ["loop", "bare"], base + "::edge": ["line"],
                         base + "::hatch": [("hatch", ("Hatch1", None), "loop")]}
    narrow, wide, extra = STANDARD["lineweights_mm"]["A3"]
    assert [doc.layer_width(f"{base}::{k}") for k in ("cut", "edge", "hatch")] == [extra, wide, narrow]
    assert result == {"cut": 2, "edge": 1, "hatch": 1, "unstyled": ["model::roof"]}
    assert "detail-a" in ds.load_spec(doc)["views"] and ds.doc_check(doc)["ok"]
    with pytest.raises(ValueError, match="cut_setup"):
        dk.cut_to_2d(doc, "nope", [WALL])


def test_d_layout_pdf_asks_for_the_frame_then_places_a_detail_at_scale(tmp_path):
    ds, dk, doc = _setup()
    dk.cut_setup(doc, "detail-a", CUT)
    for frame in (None, "", "fancy"):
        with pytest.raises(ValueError, match=r"sheet\.frame.*\?"):
            dk.layout_pdf(doc, "detail-a", frame, tmp_path / "a.pdf")
    assert doc.pages == []
    sheet = dk.layout_pdf(doc, "detail-a", "iso5457", tmp_path / "a.pdf", unit_mm=1000)
    assert doc.pages == [sheet]
    assert sheet["page"] == (420, 297) and sheet["scale"] == 50       # 8 x 6 m fits A3 at 1:50
    assert sheet["detail"] == (135.0, 88.5, 295.0, 208.5)             # 160 x 120 mm, centred
    assert sheet["frame"] == (20, 10, 410, 287)
    assert ds.load_spec(doc)["sheet"]["frame"] == "iso5457"
    assert dk.layout_pdf(doc, "detail-a", "none", tmp_path / "a.pdf", unit_mm=1000, scale=100)["frame"] is None
    with pytest.raises(ValueError, match="does not fit"):
        dk.layout_pdf(doc, "detail-a", "none", tmp_path / "a.pdf", unit_mm=1000, scale=10)
