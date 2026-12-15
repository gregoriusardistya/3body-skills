"""R2: notation, detail panels and callout anchors (rhino-gh/scripts/notate.py), on the fake doc."""
import importlib
import json

import pytest

from test_drawkit import CUT, WALL, _setup

NOTES = {"title": "Potongan A", "datum": 0.0, "levels": [{"object": "wall", "side": "min"}, {"z": 3.0}]}


def _run(notes=NOTES, style={"font": "Arial"}, out="a.pdf"):
    ds, dk, doc = _setup({"root": "builtin"})
    nt = importlib.import_module("notate")
    # cut frame: v = world z - 3 (the cut origin). Both layers end in "wall"; the object name must win.
    doc.objects = lambda layers, cut: [
        {"id": i, "name": n, "layer": WALL, "material": None, "box": box}
        for i, n, box in (("f", "floor", [-4, -3.2, 4, -3.0]), ("w", "wall", [0.1, -3.0, 0.3, -1.0]),
                          ("s", "slat", [-3.0, -1.0, 0.0, 2.0]), ("b", "beam", [-9, 0, 9, 1]))]
    doc.drawn_anchor = lambda view, ids, cut: ("w", (0.2, -2.0)) if "w" in ids else None
    dk.cut_setup(doc, "detail-a", CUT)
    ds.store_spec(doc, {**ds.load_spec(doc), "notation": {"detail-a": notes}, "style": style})
    return nt, doc, lambda: nt.annotated_pdf(doc, "detail-a", "iso5457", out, [WALL], scale=50, unit_mm=1000)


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


DIMS = [{"axis": "v", "from": ["floor", "max"], "to": ["wall", "max"]},
        {"axis": "h", "from": ["slat", "min"], "to": ["wall", "max"]}]
DETAIL = {"id": "1", "size": [0.8, 0.6], "between": ["slat", "wall"]}


def test_dimensions_join_named_object_sides_outside_the_drawing():
    nt, doc, run = _run({**NOTES, "dimensions": DIMS})
    sheet = run()
    x0, y0 = sheet["detail"][:2]
    vertical, across = [i for i in sheet["items"] if i["kind"] == "dim"]
    assert vertical["p2"][1] - vertical["p1"][1] == pytest.approx(40)               # 2 m at 1:50
    assert across["p2"][0] - across["p1"][0] == pytest.approx(66)                   # 3.3 m
    assert vertical["line"][0] < x0 - 18 and across["line"][1] < y0                 # beyond the level marks
    assert vertical["source"] == ["f", "w"] and vertical["layer"] == nt.TEXT and sheet["scale"] == 50
    title = next(i for i in sheet["items"] if i["kind"] == "text" and "SKALA" in i["text"])
    assert title["at"][1] + title["h"] < across["line"][1] and sheet["dimstyle"]["LengthResolution"] == 0


def test_detail_tag_frames_where_the_named_objects_meet():
    nt, doc, run = _run({"details": [DETAIL, {"id": "2", "size": [1, 1], "center": [2, 0, 3]}]})
    sheet = run()
    x0, y0, x1, y1 = sheet["detail"]
    boxes = [i["points"] for i in sheet["items"] if i.get("role") == "region"]
    assert boxes[0][0] == pytest.approx([(x0 + x1) / 2 + 1 - 8, (y0 + y1) / 2 - 20 - 6])   # u .05, v -1
    assert boxes[1][0] == pytest.approx([(x0 + x1) / 2 + 40 - 10, (y0 + y1) / 2 - 10])     # world x 2, z 3
    tags = [i for i in sheet["items"] if i["kind"] == "circle"]
    assert [t["radius"] for t in tags] == [5.5, 5.5] and tags[0]["source"] == ["s", "w"]
    assert {"1", "2"} <= {i["text"] for i in sheet["items"] if i["kind"] == "text"}


def test_a_dimension_to_an_object_outside_the_cut_window_is_refused():
    nt, doc, run = _run({"dimensions": [{"axis": "h", "from": ["beam", "min"], "to": ["wall", "max"]}]})
    with pytest.raises(ValueError, match="outside the cut window"):
        run()
    assert doc.pages == []


def test_a_scaled_detail_is_its_own_cut_in_a_panel_with_a_leader(tmp_path):
    panels = [{**DETAIL, "id": "2", "between": ["floor", "wall"], "scale": 10}, {**DETAIL, "scale": 10}]
    nt, doc, run = _run({"details": panels}, out=tmp_path / "a.pdf")
    sheet = run()
    spec = importlib.import_module("docstd").load_spec(doc)
    assert spec["cuts"]["detail-a-1"]["origin"] == pytest.approx([0.05, 5, 2.0])        # slat meets wall
    assert spec["cuts"]["detail-a-1"]["size"] == [0.8, 0.6] and spec["line_scales"]["detail-a-1"] == 10
    assert "3BODY::2D::detail-a-1::cut" in doc.drawn
    top, low = [i for i in sheet["items"] if i["kind"] == "detail"]
    assert top["view"] == "detail-a-1" and top["box"][1] > low["box"][3]                # highest region first
    assert top["scale"] == 10 and top["box"][2] - top["box"][0] == pytest.approx(80)
    assert sheet["detail"][2] < low["box"][0] and top["box"][2] <= 410 and low["box"][1] >= 10
    assert sorted(sheet["dashed_panels"]) == [f"3BODY::2D::detail-a-{i}::hidden" for i in (1, 2)]
    assert not [i for i in sheet["items"] if i.get("role") == "leader" or i["kind"] == "circle"]   # no long diagonal leader
    assert "1   DETAIL 1   1:10" in [i.get("text") for i in sheet["items"]]


def test_panel_marker_is_an_anchor_and_the_panel_clears_the_drawing(tmp_path):
    nt, doc, run = _run({"details": [{**DETAIL, "scale": 10}], "callouts": [{"object": "wall", "text": "Dinding"}]},
                        out=tmp_path / "a.pdf")
    sheet = run()
    data = json.loads((tmp_path / "a.anchors.json").read_text(encoding="utf-8"))
    (panel,), (region,) = data["panels"], [i for i in sheet["items"] if i.get("role") == "region"]
    assert panel["anchor_mm"] == pytest.approx(region["points"][1][0:1] + [(region["points"][1][1] + region["points"][2][1]) / 2])
    x0, y0, x1, y1 = data["bbox_mm"]
    bx0, by0, bx1, by1 = panel["box"]
    assert bx0 - x1 >= 8 + 1.2 * 2                      # room for the callout jogs between drawing and panel
    assert not (bx0 < x1 and x0 < bx1 and by0 < y1 and y0 < by1)


def test_callout_anchors_are_written_in_sheet_mm_next_to_the_pdf(tmp_path):
    nt, doc, run = _run({"callouts": [{"object": "wall", "text": "Dinding"}]}, out=tmp_path / "a.pdf")
    sheet = run()
    data = json.loads((tmp_path / "a.anchors.json").read_text(encoding="utf-8"))
    x0, y0, x1, y1 = sheet["detail"]
    (anchor,) = data["anchors"]
    assert anchor["point_mm"] == pytest.approx([(x0 + x1) / 2 + 4, (y0 + y1) / 2 - 40])
    assert (anchor["id"], anchor["layer"], anchor["material"], anchor["text"]) == ("w", WALL, None, "Dinding")
    assert data["sheet_mm"] == [420, 297] and sheet["anchors"] == str(tmp_path / "a.anchors.json")


def test_an_undrawn_callout_or_a_panel_too_big_writes_nothing(tmp_path):
    for notes, match in (({"callouts": [{"object": "floor", "text": "x"}]}, "not drawn"),
                         ({"details": [{**DETAIL, "size": [8, 6], "scale": 10}]}, "fit")):
        nt, doc, run = _run(notes, out=tmp_path / "a.pdf")
        with pytest.raises(ValueError, match=match):
            run()
        assert doc.pages == [] and not list(tmp_path.iterdir())


def test_zones_and_ground_stay_inside_the_drawing_window_and_hatches_are_counted(tmp_path):
    notes = {"ground": "beam", "callouts": [{"object": "wall", "text": "D"}], "details": [{**DETAIL, "scale": 10}]}
    nt, doc, run = _run(notes, out=tmp_path / "a.pdf")
    doc.drawn_zones = lambda view: [("f", [(-4, -3.2), (40, -3.2), (40, -3.0)])]    # far wider than the window
    doc.hatch_objects = lambda view: 2
    x0, y0, x1, y1 = run()["detail"]
    data = json.loads((tmp_path / "a.anchors.json").read_text(encoding="utf-8"))
    pts = data["zones"][0]["outline_mm"] + data["ground"]["points_mm"]
    assert all(x0 <= x <= x1 and y0 <= y <= y1 for x, y in pts)
    assert (data["hatches"], data["panels_expected"]) == (2, 1) and data["bbox_mm"] == [x0, y0, x1, y1]
