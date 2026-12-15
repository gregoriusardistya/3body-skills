"""Tests for skills/3body-drafter/scripts/dxf_categorize.py (6-category classifier + polyline normalizer).
Run: uv run --with-requirements skills/3body-drafter/requirements.txt --with pytest pytest -q tests/test_dxf_categorize.py"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "3body-drafter" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ezdxf

import dxf_categorize as CAT
import dxfkit
import stylekit as SK


def test_categorize_raw_make2d_and_rhino_layers(tmp_path):
    SK.set_font("DejaVu Sans")
    doc = ezdxf.new("R2018")
    doc.header["$LTSCALE"] = 10
    msp = doc.modelspace()
    # Raw Rhino Make2D + untidy layers across all 6 categories
    msp.add_lwpolyline([(0, 0), (5940, 0), (5940, 4200), (0, 4200)], close=True, dxfattribs={"layer": "Paper_Border"})
    msp.add_lwpolyline([(100, 100), (1000, 100), (1000, 800), (100, 800)], close=True, dxfattribs={"layer": "Shadow_Raster_BG"})
    msp.add_hatch(dxfattribs={"layer": "Default"}).paths.add_polyline_path([(200, 200), (500, 200), (500, 500), (200, 500)], is_closed=True)
    # Two touching LINEs + one duplicate LINE on Make2D$Visible -> should become 1 joined LWPOLYLINE
    msp.add_line((200, 200), (600, 200), dxfattribs={"layer": "Make2D$Visible$Walls"})
    msp.add_line((600, 200), (600, 700), dxfattribs={"layer": "Make2D$Visible$Walls"})
    msp.add_line((600, 200), (200, 200), dxfattribs={"layer": "Make2D$Visible$Walls"})  # duplicate of first segment
    msp.add_line((300, 300), (800, 300), dxfattribs={"layer": "3BODY$2D$sec$hidden"})
    msp.add_line((100, 900), (1500, 900), dxfattribs={"layer": "3BODY$2D$sec$cut"})
    msp.add_aligned_dim((200, 200), (600, 200), distance=150, dxfattribs={"layer": "Custom_Dim"}).render()
    msp.add_text("POTONGAN A", height=35, dxfattribs={"layer": "Label_Notes"}).set_placement((300, 950))

    raw_p, out_p = tmp_path / "raw.dxf", tmp_path / "clean.dxf"
    doc.saveas(raw_p)

    res = CAT.categorize_dxf(raw_p, out_p, polylines=True, dry_run=False)
    assert res["ok"] is True
    assert res["categories"]["PAPER"] == 1
    assert res["categories"]["RASTER"] == 1
    assert res["categories"]["HATCH"] == 1
    assert res["categories"]["DRAWING"] >= 3
    assert res["categories"]["ANNOTATION"] == 1
    assert res["categories"]["TEXT"] == 1
    assert res["joined"] >= 1
    assert res["deduped"] >= 1

    clean = ezdxf.readfile(out_p)
    layers_by_type = [(e.dxftype(), e.dxf.layer) for e in clean.modelspace()]
    assert ("TEXT", "A-ANNO-TEXT") in layers_by_type
    assert ("DIMENSION", "A-ANNO-DIM") in layers_by_type
    assert ("HATCH", "A-HATCH") in layers_by_type
    assert any(t == "LWPOLYLINE" and l == "A-STRC-EDGE" for t, l in layers_by_type)
    assert any(t == "LWPOLYLINE" and l == "A-HIDD" for t, l in layers_by_type)
    assert any(t == "LWPOLYLINE" and l == "A-STRC-CONC" for t, l in layers_by_type)
    assert not any(t == "LINE" and l.startswith("A-STRC") for t, l in layers_by_type)


def test_categorize_dry_run_and_cli_json(tmp_path):
    SK.set_font("DejaVu Sans")
    doc = dxfkit.new_doc("A2", 10)
    msp = doc.modelspace()
    sh = dxfkit.Sheet("A2", 10, frame="iso5457")
    dxfkit.frame(msp, sh)
    msp.add_line((500, 500), (1500, 500), dxfattribs={"layer": "A-STRC-EDGE"})
    p = tmp_path / "s.dxf"
    doc.saveas(p)
    before_bytes = p.read_bytes()
    out_p = tmp_path / "never_written.dxf"
    res = CAT.categorize_dxf(p, out_p, dry_run=True)
    assert res["dry_run"] is True and not out_p.exists() and p.read_bytes() == before_bytes
    assert json.loads(json.dumps(res))["categories"]["PAPER"] == 6
