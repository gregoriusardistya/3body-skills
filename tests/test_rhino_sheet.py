"""Tests for rhino_sheet.py and multi-view / portrait / no-stray-file enhancements in drawkit & notate.
Run: uv run --with-requirements skills/3body-drafter/requirements.txt --with pytest pytest -q tests/test_rhino_sheet.py"""
import importlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
DRAFTER_SCRIPTS = ROOT / "skills" / "3body-drafter" / "scripts"
RHINO_SCRIPTS = ROOT / "skills" / "3body-rhino-gh" / "scripts"
for p in (str(DRAFTER_SCRIPTS), str(RHINO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from PIL import Image

import dxfkit
import hatches
import rhino_sheet
import stylekit as SK
from test_drawkit import CUT, WALL, FakeDraw, _setup


class FakeRhinoSheetPort:
    def __init__(self):
        self.layers = {}
        self.objects = {}
        self.pictures = []
        self.tabs = []
        self.pdfs = []

    def ensure_sheet_layer(self, path, plot_weight_mm=0.25, linetype="Continuous", rgb=None):
        self.layers[path] = {"width": plot_weight_mm, "linetype": linetype, "rgb": rgb}
        return len(self.layers)

    def clear_generated(self, sheet_root):
        self.objects = {k: v for k, v in self.objects.items() if not k.startswith(sheet_root)}

    def add_geometry(self, layer_path, items, sheet_root, slot_origin):
        self.objects.setdefault(layer_path, []).append((slot_origin, items))

    def add_picture_frame(self, layer_path, image_path, box_model, sheet_root):
        self.pictures.append({"layer": layer_path, "path": image_path, "box": box_model, "root": sheet_root})

    def create_layout_tab(self, tab_name, paper_mm, scale, slot_center_mm, visible_root, keep_active=True):
        self.tabs.append({"name": tab_name, "paper_mm": paper_mm, "scale": scale,
                          "center": slot_center_mm, "visible_root": visible_root, "keep_active": keep_active})
        return tab_name

    def export_layout_pdf(self, tab_names, out_pdf):
        self.pdfs.append((list(tab_names), str(out_pdf)))
        return str(out_pdf)


def _make_dxf(path, size="A2", orient="landscape", scale=10, raster=None):
    SK.set_font("DejaVu Sans")
    doc = dxfkit.new_doc(size, scale)
    msp = doc.modelspace()
    sh = dxfkit.Sheet(size, scale, frame="iso5457", orientation=orient)
    dxfkit.frame(msp, sh)
    if raster:
        dxfkit.add_raster_underlay(msp, sh, raster, [30, 30, 200, 180], name="bg")
    poly = [(600, 600), (2000, 600), (2000, 1800), (600, 1800)]
    msp.add_lwpolyline(poly, close=True, dxfattribs={"layer": "A-STRC-CONC"})
    hatches.fill(msp, "concrete", poly, scale)
    dxfkit.dim_aligned(msp, sh, (600, 600), (2000, 600), -250)
    dxfkit.text(msp, f"SHEET {size}", (700, 2000), h=sh.th("t"), bold=True)
    doc.saveas(path)


def test_rhino_sheet_extract_plan_and_materialize_zero_stray_files(tmp_path):
    img_p = tmp_path / "ao.png"
    Image.new("RGBA", (32, 32), (100, 100, 100, 255)).save(img_p)
    d1, d2 = tmp_path / "S01.dxf", tmp_path / "S02.dxf"
    _make_dxf(d1, "A2", "landscape", 10, raster=img_p)
    _make_dxf(d2, "A3", "portrait", 20)

    port = FakeRhinoSheetPort()
    res = rhino_sheet.materialize(port, [d1, d2], export_pdf=None)
    assert res["ok"] is True and res["pdf"] is None and port.pdfs == []
    assert res["sheets"] == ["S01", "S02"]
    assert res["slots"]["S01"] == [0.0, 0.0]
    assert res["slots"]["S02"][0] >= 5940.0 * 1.1  # non-overlapping Model Space slot

    # All 6 canonical categories exist as Rhino layers for both sheets
    for nm in ("S01", "S02"):
        for cat_lay in ("01_PAPER", "02_RASTER", "03_HATCH", "04_DRAWING", "05_ANNOTATION", "06_TEXT"):
            assert any(k.startswith(f"3BODY::SHEETS::{nm}::{cat_lay}") for k in port.layers)
    assert len(port.pictures) == 1 and port.pictures[0]["layer"] == "3BODY::SHEETS::S01::02_RASTER::A-RASTER-IMAGE"
    assert len(port.tabs) == 2
    assert port.tabs[0]["paper_mm"] == [594.0, 420.0] and port.tabs[0]["scale"] == 10.0
    assert port.tabs[1]["paper_mm"] == [297.0, 420.0] and port.tabs[1]["scale"] == 20.0
    # Zero unexpected files written to tmp_path or CWD
    assert sorted(p.name for p in tmp_path.iterdir()) == ["S01.dxf", "S02.dxf", "ao.png"]


def test_drawkit_multiview_slots_portrait_and_no_stray_pdf(tmp_path):
    ds, dk, doc = _setup({"root": "builtin"})
    spec = ds.load_spec(doc)
    spec["orientation"] = "portrait"
    ds.store_spec(doc, spec)

    dk.cut_setup(doc, "sec-1", CUT)
    dk.cut_setup(doc, "sec-2", CUT)
    dk.cut_to_2d(doc, "sec-1", [WALL], scale=50)
    dk.cut_to_2d(doc, "sec-2", [WALL], scale=50)

    slots = ds.load_spec(doc).get("view_slots", {})
    assert "sec-1" not in slots
    assert slots["sec-2"][0] > 8.0

    # Place raster underlay without errors
    doc.rasters = []
    doc.add_picture_frame = lambda path, layer, origin, w, h: doc.rasters.append((path, layer, origin, w, h))
    info = dk.place_raster_underlay(doc, "sec-2", tmp_path / "pass.png")
    assert info["layer"] == "3BODY::2D::sec-2::raster" and len(doc.rasters) == 1

    # build_layout creates page with out=None and portrait page size (297 x 420 for A3)
    sheet = dk.build_layout(doc, "sec-2", "iso5457")
    assert sheet["out"] is None and sheet["page"] == (297, 420) and sheet["slot_origin"] == slots["sec-2"]


def test_notate_layout_writes_user_text_and_zero_files(tmp_path):
    ds, dk, doc = _setup({"root": "builtin"})
    nt = importlib.import_module("notate")
    doc.objects = lambda layers, cut: [{"id": "w", "name": "wall", "layer": WALL, "material": None, "box": [0.1, -3.0, 0.3, -1.0]}]
    doc.drawn_anchor = lambda view, ids, cut: ("w", (0.2, -2.0))
    dk.cut_setup(doc, "detail-a", CUT)
    ds.store_spec(doc, {**ds.load_spec(doc), "style": {"font": "Arial"},
                        "notation": {"detail-a": {"callouts": [{"object": "wall", "text": "Wall"}]}}})
    sheet = nt.annotate_layout(doc, "detail-a", "iso5457", [WALL], scale=50, unit_mm=1000)
    assert sheet["out"] is None and "anchors" not in sheet
    assert json.loads(doc.get_text("3body.anchors.detail-a"))["anchors"][0]["id"] == "w"
    assert list(tmp_path.iterdir()) == []
