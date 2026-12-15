"""Core regression & feature tests for 3body-drafter scripts.
Run: uv run --with-requirements skills/3body-drafter/requirements.txt --with pytest pytest -q tests/test_drafter_core.py"""
import io
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "3body-drafter" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ezdxf
import pypdf
import pytest
from PIL import Image

import annotate
import axon
import detailkit
import dxfkit
import export_check
import export_sheet
import lineweights
import qa_text
import sheetset
import stylekit as SK
import verify_dxf


def _use_default_test_font():
    SK.set_font("DejaVu Sans")


def test_cut_weight_for_thickness_scales_and_clamps():
    assert lineweights.cut_weight_for_thickness(0.23, "A2") == 0.35
    assert lineweights.cut_weight_for_thickness(0.5, "A2") == 0.5
    assert lineweights.cut_weight_for_thickness(2.0, "A2") == 1.0
    assert lineweights.cut_weight_for_thickness(0.25, "A1") == 0.5


def test_portrait_sheet_export_and_check(tmp_path):
    _use_default_test_font()
    doc = dxfkit.new_doc("A3", 20, kind="section")
    msp = doc.modelspace()
    sh = dxfkit.Sheet("A3", 20, frame="iso5457", orientation="portrait")
    assert sh.paper_mm == (297, 420)
    dxfkit.frame(msp, sh)
    msp.add_lwpolyline([(1000, 1000), (4000, 1000), (4000, 5000), (1000, 5000)],
                       close=True, dxfattribs={"layer": "A-STRC-CONC", **dxfkit.lw(0.5)})
    msp.add_line((1000, 2000), (4000, 2000), dxfattribs={"layer": "A-VIEW-BEYOND", **dxfkit.lw(0.18)})
    dxfkit.title_block(msp, sh, dict(owner="STUDIO", doctype="SECTION", title="PORTRAIT TEST",
                                     subtitle="A3", dwgno="A-301", scale="1:20", status="DRAFT", rev="R0", date="2026", sheet="1/1", by="3B"))
    dxf_p = tmp_path / "p.dxf"
    doc.saveas(dxf_p)
    assert verify_dxf.verify(str(dxf_p)) == []
    pdf_p, svg_p = tmp_path / "p.pdf", tmp_path / "p.svg"
    loaded = export_sheet.load(str(dxf_p))
    export_sheet.write_pdf(str(pdf_p), [loaded])
    export_sheet.write_svg(str(svg_p), loaded)
    f_pdf, is_fl = export_check.check_pdf(str(pdf_p))
    assert not f_pdf and not is_fl
    assert not export_check.check_svg(str(svg_p), frameless=is_fl)
    pg = pypdf.PdfReader(str(pdf_p)).pages[0]
    assert round(float(pg.mediabox.width) / 72 * 25.4) == 297
    assert round(float(pg.mediabox.height) / 72 * 25.4) == 420


def test_frameless_sheet_color_accent_and_raster_underlay(tmp_path):
    _use_default_test_font()
    img_p = tmp_path / "shadow.png"
    Image.new("RGBA", (40, 30), (20, 40, 80, 180)).save(img_p)

    doc = dxfkit.new_doc("A2", 10)
    msp = doc.modelspace()
    sh = dxfkit.Sheet("A2", 10, frame="none")
    dxfkit.frame(msp, sh)
    dxfkit.set_look(doc, bg_rgb=(0, 99, 255), ink_rgb=(255, 255, 255), accent_rgb=(255, 194, 56))
    dxfkit.add_raster_underlay(msp, sh, img_p, [50, 50, 350, 280], name="shadow")
    msp.add_lwpolyline([(800, 800), (3000, 800), (3000, 2400), (800, 2400)],
                       close=True, dxfattribs={"layer": "A-STRC-CONC", **dxfkit.lw(0.5)})
    msp.add_line((800, 1400), (3000, 1400), dxfattribs={"layer": "X-ACC-WATER", **dxfkit.lw(0.35)})
    msp.add_line((800, 1800), (3000, 1800), dxfattribs={"layer": "A-VIEW-BEYOND", **dxfkit.lw(0.18)})
    dxfkit.title_block(msp, sh, dict(title="BLUEPRINT TEST", dwgno="S-01", sheet="1/1", scale="1:10", status="DRAFT", rev="R0", date="2026"))
    dxfkit.text(msp, "CENTERED TAG", (2000, 1500), h=sh.th("n"), align=dxfkit.TA.MIDDLE_CENTER)
    dxfkit.stack_order(doc)

    dxf_p = tmp_path / "marine.dxf"
    doc.saveas(dxf_p)
    assert verify_dxf.verify(str(dxf_p)) == []

    pdf_p, svg_p = tmp_path / "marine.pdf", tmp_path / "marine.svg"
    loaded = export_sheet.load(str(dxf_p))
    assert loaded.warn == set()
    export_sheet.write_pdf(str(pdf_p), [loaded])
    export_sheet.write_svg(str(svg_p), loaded)
    f_pdf, is_fl = export_check.check_pdf(str(pdf_p))
    assert is_fl and not f_pdf
    assert not export_check.check_svg(str(svg_p), frameless=True)

    reader = pypdf.PdfReader(str(pdf_p))
    assert "/XObject" in reader.pages[0]["/Resources"]
    stream_txt = reader.pages[0].get_contents().get_data().decode("latin1")
    assert "0.000 0.388 1.000 rg" in stream_txt
    assert "1.000 0.761 0.220 RG" in stream_txt
    svg_txt = svg_p.read_text(encoding="utf-8")
    assert "data:image/png;base64," in svg_txt and "#ffc238" in svg_txt


def test_text_valign_center_and_unicode_pdf_safe(tmp_path):
    _use_default_test_font()
    doc = dxfkit.new_doc("A4", 10)
    msp = doc.modelspace()
    sh = dxfkit.Sheet("A4", 10, frame="iso5457")
    dxfkit.frame(msp, sh)
    dxfkit.title_block(msp, sh, dict(owner="O", doctype="D", title="T", dwgno="1", scale="1:10", status="DRAFT", rev="R0", date="2026", sheet="1/1", by="B"))
    msp.add_lwpolyline([(400, 400), (1000, 400)], dxfattribs={"layer": "A-STRC-CONC", **dxfkit.lw(0.5)})
    msp.add_line((400, 600), (1000, 600), dxfattribs={"layer": "A-VIEW-BEYOND", **dxfkit.lw(0.18)})
    dxfkit.text(msp, "MID", (800, 1200), h=sh.th("n"), align=dxfkit.TA.MIDDLE_CENTER)
    dxfkit.text(msp, "CHECK \u2265 2.5 \u00b1 0.1", (800, 1400), h=sh.th("n"))
    dxf_p = tmp_path / "txt.dxf"
    doc.saveas(dxf_p)
    sh_loaded = export_sheet.load(str(dxf_p))
    mid_item = next(p for p in sh_loaded.prims if p[0] == "text" and p[2][3] == "MID")
    assert mid_item[2][5] == 1 and mid_item[2][6] == 2  # ha=1, va=2 preserved
    pdf_p = tmp_path / "txt.pdf"
    export_sheet.write_pdf(str(pdf_p), [sh_loaded])
    extracted = pypdf.PdfReader(str(pdf_p)).pages[0].extract_text()
    assert ">=" in extracted and "MID" in extracted


def test_detailkit_and_annotator_avoid_grid_and_reject_empty_note():
    _use_default_test_font()
    doc = dxfkit.new_doc("A2", 10)
    msp = doc.modelspace()
    sh = dxfkit.Sheet("A2", 10, frame="iso5457")
    dxfkit.frame(msp, sh)
    with pytest.raises(ValueError, match="empty"):
        annotate.Note((100, 100), ["   "])

    d = detailkit.Detail(msp, sh, (2000, 1500), 5)
    d.rect(0, 0, 300, 300, "A-STRC-TIMB")
    d.axis((-100, 150), (400, 150))
    d.note(["TOP CHORD 300 X 300"], (150, 260), side=1)
    bad = d.place_notes((-120, -50, 420, 350), (20, 20, 560, 400))
    assert bad == []


def test_qa_text_catches_rotated_mtext_and_touching_blocks(tmp_path):
    _use_default_test_font()
    doc = dxfkit.new_doc("A3", 10)
    msp = doc.modelspace()
    sh = dxfkit.Sheet("A3", 10, frame="iso5457")
    dxfkit.frame(msp, sh)
    dxfkit.title_block(msp, sh, dict(owner="O", doctype="D", title="T", dwgno="1", scale="1:10", status="DRAFT", rev="R0", date="2026", sheet="1/1", by="B"))
    msp.add_mtext("BLOCK ONE", dxfattribs={"layer": "A-ANNO-TEXT", "char_height": 30, "insert": (600, 1200)})
    msp.add_text("ROTATED", height=30, rotation=90, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((640, 1130))
    msp.add_text("TOUCH A", height=30, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((1500, 1500))
    msp.add_text("TOUCH B", height=30, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((1500, 1465))
    p = tmp_path / "qa.dxf"
    doc.saveas(p)
    fails, _warns = qa_text.run(str(p))
    assert any("text/text" in f for f in fails)
    assert any("text/gap" in f or "text/text" in f for f in fails)


def test_verify_dxf_catches_out_of_paper_and_bad_dim_override(tmp_path):
    _use_default_test_font()
    doc = dxfkit.new_doc("A4", 10)
    msp = doc.modelspace()
    sh = dxfkit.Sheet("A4", 10, frame="none")
    dxfkit.frame(msp, sh)
    msp.add_line((0, 0), (3500, 0), dxfattribs={"layer": "A-STRC-CONC"})  # > 2970 mm paper width
    dim = msp.add_aligned_dim((200, 200), (700, 200), distance=100, override={"dimtxt": 25}, dxfattribs={"layer": "A-ANNO-DIM"})
    dim.dimension.dxf.text = "9999"
    dim.render()
    p = tmp_path / "bad.dxf"
    doc.saveas(p)
    fails = verify_dxf.verify(str(p))
    assert any("outside frame" in f for f in fails)
    assert any("dimension override" in f for f in fails)


def test_axon_to_dxf_and_sheetset_uniform_paper(tmp_path):
    _use_default_test_font()
    doc = dxfkit.new_doc("A2", 10)
    msp = doc.modelspace()
    sh = dxfkit.Sheet("A2", 10, frame="iso5457")
    dxfkit.frame(msp, sh)
    dxfkit.title_block(msp, sh, dict(owner="O", doctype="AXO", title="AXO", dwgno="A-1", scale="NTS", status="DRAFT", rev="R0", date="2026", sheet="1/1", by="B"))
    a = axon.Axo("iso")
    a.extrude_along([(-200, 0), (0, 300), (200, 0)], 0, 400, hatch="diag")
    a.tag(1, (0, 0, 300), (150, 150))
    a.to_dxf(doc, sh, origin=(2500, 1800), scale_factor=1.0)
    dxf_p = tmp_path / "axo.dxf"
    doc.saveas(dxf_p)
    assert verify_dxf.verify(str(dxf_p)) == []
    assert qa_text.run(str(dxf_p))[0] == []

    # sheetset rejects mixed paper sizes
    p1, p2 = tmp_path / "a2.pdf", tmp_path / "a3.pdf"
    doc2 = dxfkit.new_doc("A3", 10)
    sh2 = dxfkit.Sheet("A3", 10, frame="iso5457")
    dxfkit.frame(doc2.modelspace(), sh2)
    dxfkit.title_block(doc2.modelspace(), sh2, dict(owner="O", doctype="D", title="T", dwgno="2", scale="1:10", status="DRAFT", rev="R0", date="2026", sheet="1/1", by="B"))
    dxf2_p = tmp_path / "a3.dxf"
    doc2.saveas(dxf2_p)
    export_sheet.write_pdf(str(p1), [export_sheet.load(str(dxf_p))])
    export_sheet.write_pdf(str(p2), [export_sheet.load(str(dxf2_p))])
    with pytest.raises(ValueError, match="mixed paper sizes"):
        sheetset.merge(str(tmp_path / "merged.pdf"), [str(p1), str(p2)])
