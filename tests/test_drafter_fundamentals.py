"""Fundamental drafting rules from Galileo library wired into standard.json, dxfkit, dxf_categorize, verify_dxf, and rhino_sheet."""
import json
import sys
from pathlib import Path

import ezdxf
import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "3body-drafter" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import dxf_categorize as CAT  # noqa: E402
import dxfkit  # noqa: E402
import rhino_sheet  # noqa: E402
import verify_dxf  # noqa: E402


@pytest.fixture(autouse=True)
def _font_setup(monkeypatch):
    from matplotlib import font_manager as fm
    import stylekit as SK

    ttf = fm.findfont(fm.FontProperties(family="DejaVu Sans", weight="normal"))
    bold = fm.findfont(fm.FontProperties(family="DejaVu Sans", weight="bold"))
    monkeypatch.setattr(SK, "_current", (ttf, bold))


def _base_sheet(scale=50, frame="iso5457", kind=None, mode=None):
    d = dxfkit.new_doc("A2", scale=scale, kind=kind or "detail")
    sh = dxfkit.Sheet("A2", scale=scale, frame=frame)
    msp = d.modelspace()
    dxfkit.frame(msp, sh)
    dxfkit.title_block(msp, sh, {
        "owner": "3BODY", "title": "TEST SHEET", "subtitle": "UNIT",
        "doctype": "TEST", "status": "DRAFT", "rev": "A",
        "date": "2026-12-07", "sheet": "1/1", "scale": f"1:{scale}",
        "dwgno": "A-01", "by": "TEST",
    })
    if kind or mode:
        dxfkit.set_drawing_meta(d, kind=kind, mode=mode, scale=scale)
    return d, sh, msp


def test_standard_json_has_cited_fundamentals():
    std = json.loads((ROOT / "skills" / "3body-drafter" / "references" / "standard.json").read_text(encoding="utf-8"))
    for sec in ("linetype_conventions", "scale_lod", "drawing_checklists", "sheet_composition"):
        assert sec in std, f"missing {sec}"

    roles = std["linetype_conventions"]["roles"]
    for key in ("cut", "ground_line", "object_visible", "beyond", "hidden_overhead", "center_grid", "cutting_plane"):
        assert key in roles and "source" in roles[key]

    for sc in ("500", "200", "100", "50", "20", "10", "5", "1"):
        assert sc in std["scale_lod"] and "source" in std["scale_lod"][sc]
    assert std["scale_lod"]["100"]["poche_mode"] == "solid_black"
    assert std["scale_lod"]["10"]["poche_mode"] == "hatch_by_material"

    for kind in ("site", "plan", "roof", "section", "elevation", "detail", "axonometric"):
        assert kind in std["drawing_checklists"] and "source" in std["drawing_checklists"][kind]

    comp = std["sheet_composition"]
    assert comp["working"]["spacing_factor"] < comp["presentation"]["spacing_factor"]
    assert comp["sequence_order"][0] == "site"


def test_dxfkit_helpers_and_new_layers_categorize():
    assert dxfkit.lod_for_scale(10)["tier"] == "construction_detail"
    assert dxfkit.lod_for_scale(100)["poche_mode"] == "solid_black"
    chk = dxfkit.checklist_for("plan", mode="working")
    assert "3_tier_exterior_dimensions" in chk["required"]
    chk_pres = dxfkit.checklist_for("plan", mode="presentation")
    assert "3_tier_exterior_dimensions" not in chk_pres["required"]

    d, sh, msp = _base_sheet(scale=50)
    gl = dxfkit.ground_line(msp, sh, 2000, 12000, 1000)
    assert gl.dxf.layer == "A-STRC-GROUND"
    assert gl.dxf.lineweight >= 35
    ov = msp.add_line((2500, 2000), (6500, 2000), dxfattribs={"layer": "A-HIDD-OVERHEAD"})
    cp = msp.add_line((4000, 1000), (4000, 5000), dxfattribs={"layer": "A-ANNO-CUT"})
    assert CAT.classify_entity(gl) == ("DRAWING", "A-STRC-GROUND")
    assert CAT.classify_entity(ov) == ("DRAWING", "A-HIDD-OVERHEAD")
    assert CAT.classify_entity(cp) == ("ANNOTATION", "A-ANNO-CUT")
    assert CAT.classify_entity(ov, raw_layer="Model::2D::Overhead") == ("DRAWING", "A-HIDD-OVERHEAD")
    assert CAT.classify_entity(cp, raw_layer="Model::2D::CutPlane") == ("ANNOTATION", "A-ANNO-CUT")


def test_verify_rejects_bad_linetypes_and_missing_checklists(tmp_path):
    # 1. Hidden layer with Continuous override -> FAIL
    d, sh, msp = _base_sheet(scale=50, kind="plan", mode="working")
    msp.add_lwpolyline([(4000, 4000), (9000, 4000), (9000, 8000), (4000, 8000)], close=True,
                       dxfattribs={"layer": "A-STRC-CONC"})
    msp.add_line((4000, 5000), (9000, 5000), dxfattribs={"layer": "A-HIDD-OVERHEAD", "linetype": "Continuous"})
    msp.add_line((3500, 4000), (3500, 8000), dxfattribs={"layer": "A-ANNO-DIM"})
    dxfkit.grid_bubble(msp, sh, (4000, 9000), "A")
    p = tmp_path / "bad_lt.dxf"
    d.saveas(p)
    fails = verify_dxf.verify(str(p), kind="plan", mode="working")
    assert any("linetype convention" in f and "A-HIDD" in f for f in fails), fails

    # 2. A-GRID using Continuous -> FAIL
    d, sh, msp = _base_sheet(scale=50, kind="plan", mode="working")
    msp.add_lwpolyline([(4000, 4000), (9000, 4000)], dxfattribs={"layer": "A-STRC-CONC"})
    msp.add_line((4000, 3500), (4000, 8500), dxfattribs={"layer": "A-GRID", "linetype": "Continuous"})
    msp.add_line((3500, 4000), (3500, 8000), dxfattribs={"layer": "A-ANNO-DIM"})
    dxfkit.grid_bubble(msp, sh, (4000, 9000), "A")
    p_grid = tmp_path / "bad_grid.dxf"
    d.saveas(p_grid)
    fails = verify_dxf.verify(str(p_grid), kind="plan", mode="working")
    assert any("linetype convention" in f and "A-GRID" in f for f in fails), fails

    # 3. Detail at 1:200 without hatch or dimensions -> FAIL
    d, sh, msp = _base_sheet(scale=200, kind="detail", mode="working")
    msp.add_lwpolyline([(8000, 8000), (20000, 8000)], dxfattribs={"layer": "A-STRC-CONC"})
    p_det = tmp_path / "bad_det.dxf"
    d.saveas(p_det)
    fails = verify_dxf.verify(str(p_det), kind="detail", mode="working")
    assert any("outside typical range" in f for f in fails)
    assert any("missing material hatch" in f for f in fails)
    assert any("missing dimensions" in f for f in fails)

    # 4. Elevation carrying cut-profile layer -> FAIL
    d, sh, msp = _base_sheet(scale=100, kind="elevation", mode="working")
    msp.add_lwpolyline([(6000, 5000), (22000, 12000)], dxfattribs={"layer": "A-STRC-EDGE"})
    msp.add_line((6000, 5000), (10000, 5000), dxfattribs={"layer": "A-STRC-CONC"})
    dxfkit.ground_line(msp, sh, 4000, 26000, 5000)
    p_el = tmp_path / "bad_elev.dxf"
    d.saveas(p_el)
    fails = verify_dxf.verify(str(p_el), kind="elevation", mode="working")
    assert any("elevation checklist" in f and "A-STRC-CONC" in f for f in fails)


def test_verify_passes_conforming_views_and_composition(tmp_path):
    # Conforming working plan at 1:50 with good coverage
    d, sh, msp = _base_sheet(scale=50, kind="plan", mode="working")
    msp.add_lwpolyline([(3000, 3500), (20000, 3500), (20000, 17000), (3000, 17000)],
                       close=True, dxfattribs={"layer": "A-STRC-CONC"})
    msp.add_line((3000, 5000), (20000, 5000), dxfattribs={"layer": "A-HIDD-OVERHEAD"})
    msp.add_line((3000, 3200), (3000, 17500), dxfattribs={"layer": "A-GRID"})
    msp.add_line((3000, 2900), (20000, 2900), dxfattribs={"layer": "A-ANNO-DIM"})
    dxfkit.grid_bubble(msp, sh, (3000, 18000), "A")
    dxfkit.north_arrow(msp, sh, (22000, 16000))
    dxfkit.stack_order(d)
    p = tmp_path / "good_plan.dxf"
    d.saveas(p)
    assert verify_dxf.verify(str(p), check_composition=True) == []

    # Presentation sheet spacing > working sheet spacing in rhino_sheet.plan_sheets
    d2, sh2, msp2 = _base_sheet(scale=50, kind="plan", mode="presentation")
    msp2.add_lwpolyline([(3000, 3500), (15000, 3500), (15000, 14000), (3000, 14000)],
                        close=True, dxfattribs={"layer": "A-STRC-CONC"})
    p2 = tmp_path / "pres_plan.dxf"
    d2.saveas(p2)
    plan_w = rhino_sheet.plan_sheets([str(p), str(p2)])
    plan_p = rhino_sheet.plan_sheets([str(p2), str(p)])
    assert plan_w["sheets"][0]["mode"] == "working"
    assert plan_p["sheets"][0]["mode"] == "presentation"
    assert plan_p["sheets"][1]["slot_origin"][0] > plan_w["sheets"][1]["slot_origin"][0]
