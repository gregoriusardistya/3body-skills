"""R2a: title with scale, scale bar and level marks (rhino-gh/scripts/notate.py), on the fake doc."""
import importlib

import pytest

from test_drawkit import CUT, WALL, _setup

NOTES = {"title": "Potongan A", "datum": 0.0, "levels": [{"object": "wall", "side": "min"}, {"z": 3.0}]}


def _run(notes=NOTES, style={"font": "Arial"}):
    ds, dk, doc = _setup({"root": "builtin"})
    nt = importlib.import_module("notate")
    # cut frame: v = world z - 3 (the cut origin). Both layers end in "wall"; the object name must win.
    doc.objects = lambda layers, cut: [
        {"id": i, "name": n, "layer": WALL, "material": None, "box": box}
        for i, n, box in (("f", "floor", [-4, -3.2, 4, -3.0]), ("w", "wall", [0.1, -3.0, 0.3, -1.0]))]
    dk.cut_setup(doc, "detail-a", CUT)
    ds.store_spec(doc, {**ds.load_spec(doc), "notation": {"detail-a": notes}, "style": style})
    return nt, doc, lambda: nt.annotated_pdf(doc, "detail-a", "iso5457", "a.pdf", [WALL], scale=50, unit_mm=1000)


def test_title_scale_bar_and_levels_come_from_the_model_on_one_text_layer():
    nt, doc, run = _run()
    sheet = run()
    texts = {i["text"]: i for i in sheet["items"] if i["kind"] == "text"}
    assert set(texts) == {"POTONGAN A   SKALA 1:50", "0", "1", "2 m", "±0.00", "+3.00"}
    assert {i["layer"] for i in texts.values()} == {nt.TEXT} and min(i["h"] for i in texts.values()) >= 2.5
    assert all(i["source"] for i in sheet["items"]) and texts["±0.00"]["source"] == ["w"]
    x0, y0, x1, y1 = sheet["detail"]
    assert texts["±0.00"]["at"][1] == pytest.approx((y0 + y1) / 2 - 60 + 0.8)   # z 0 is 3 m under the origin
    assert texts["±0.00"]["at"][0] < x0 and texts["2 m"]["at"][0] - texts["0"]["at"][0] == pytest.approx(40)
    assert texts["0"]["at"][1] > 15 and y1 <= 287 and doc.pages == [sheet]


def test_missing_font_or_object_or_room_is_refused_before_drawing():
    for kwargs, match in (({"style": {}}, "style.font"), ({"notes": {"levels": [{"object": "roof"}]}}, "roof"),
                          ({"notes": {"levels": [{"z": 0}, {"z": 0.1}]}}, "too close")):
        nt, doc, run = _run(**kwargs)
        with pytest.raises(ValueError, match=match):
            run()
        assert doc.pages == []
