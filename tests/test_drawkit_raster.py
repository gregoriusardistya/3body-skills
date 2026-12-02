"""R6: raster passes sit exactly under the vector linework (same camera, same paper window, 1 px)."""
import copy
import importlib
import json
import math

import pytest

from test_handoff import ANCHORS, files            # noqa: F401  (fixture)

PPM = 4                                           # px per paper mm
WINDOW = [10, 20, 300, 400]                       # drawing window on the sheet (paper mm)
WINDOW_P = [10, 20, 154, 116]                     # perspective window: same 3:2 proportions as its cut
PAR = {"origin": [5, 5, 2], "normal": [0, -1, 0], "size": [29, 38], "depth": 6, "type": "section"}
PERSP = {"origin": [0, 10, 1.6], "normal": [0, -10, 0], "size": [14.4, 9.6], "depth": 50, "type": "perspective",
         "camera": {"location": [0, 0, 1.6], "target": [0, 10, 1.6], "lens_mm": 25}}
POINTS = [[3, 5, 1], [8, 6, 4], [5, 4, 2]]


def _dr():
    return importlib.import_module("drawkit_raster")


class FakePort:
    """Stands in for Rhino: projects with the frustum it was given, as Rhino's own viewport does."""
    def __init__(self, sun=None):
        self.sun, self.shots, self.sun_set = sun, [], None

    def unit_mm(self):
        return 1000.0                             # model in metres

    def sun_location(self):
        return self.sun

    def set_sun(self, when, lat, lon, utc_offset=0):
        self.sun_set = (when, lat, lon)

    def materials_of(self, names):
        return {n: [f"id-{n}"] for n in names}

    def capture(self, cam, px, cfg, out, members=None):
        self.shots.append({"cam": cam, "px": px, "cfg": cfg, "out": out, "members": members})

    def screen_px(self, cam, px, points):
        """Pixel of each point from the frustum (l, r, b, t at the target distance) like a real viewport."""
        loc, tgt, up = cam["location"], cam["target"], cam["up"]
        fwd = [b - a for a, b in zip(loc, tgt)]
        d = math.hypot(*fwd)
        fwd = [v / d for v in fwd]
        right = [fwd[1] * up[2] - fwd[2] * up[1], fwd[2] * up[0] - fwd[0] * up[2], fwd[0] * up[1] - fwd[1] * up[0]]
        n = math.hypot(*right)
        right = [v / n for v in right]
        upv = [right[1] * fwd[2] - right[2] * fwd[1], right[2] * fwd[0] - right[0] * fwd[2], right[0] * fwd[1] - right[1] * fwd[0]]
        out = []
        for p in points:
            v = [a - b for a, b in zip(p, loc)]
            depth = sum(a * b for a, b in zip(v, fwd))
            k = d / depth if cam["kind"] == "perspective" else 1.0
            x, y = sum(a * b for a, b in zip(v, right)) * k, sum(a * b for a, b in zip(v, upv)) * k
            out.append([(x / cam["width"] + 0.5) * px[0], (0.5 - y / cam["height"]) * px[1]])
        return out


@pytest.mark.parametrize("cut,win,scale", [(PAR, WINDOW, 100), (PERSP, WINDOW_P, None)], ids=["parallel", "perspective"])
def test_pass_pixels_match_vector_anchors_within_one_px(cut, win, scale):
    dr, port = _dr(), FakePort()
    cam = dr.camera(cut, port.unit_mm(), win, scale=scale)
    px = dr.px_size(win, PPM)
    got = port.screen_px(cam, px, POINTS)
    for p, g in zip(POINTS, got):
        want = dr.to_px(dr.project(p, cam, win), win, PPM)      # where the vector drawing puts the anchor
        assert abs(g[0] - want[0]) <= 1 and abs(g[1] - want[1]) <= 1, (p, g, want)
    assert dr.registration_error(cam, px, win, PPM, POINTS, got) <= 1


def test_a_window_that_does_not_match_the_cut_is_refused():
    dr = _dr()
    with pytest.raises(ValueError, match="1:50"):
        dr.camera(PAR, 1000.0, WINDOW, scale=50)
    with pytest.raises(ValueError, match="proportions"):
        dr.camera(PERSP, 1000.0, WINDOW)


def test_registration_error_catches_a_flipped_or_wrong_sized_pass():
    dr, port = _dr(), FakePort()
    cam = dr.camera(PAR, 1000.0, WINDOW, scale=100)
    px = dr.px_size(WINDOW, PPM)
    flipped = [[x, px[1] - y] for x, y in port.screen_px(cam, px, POINTS)]
    assert dr.registration_error(cam, px, WINDOW, PPM, POINTS, flipped) > 1
    assert dr.px_size(WINDOW, PPM) == [1160, 1520]


def test_standard_json_holds_the_passes_as_data():
    dr = _dr()
    rules = dr.rules()
    assert {"shadow", "ao_or_shade", "depth"} <= set(rules["passes"]) and rules["px_per_mm"] > 0
    assert rules["passes"]["shadow"]["sun"] is True and rules["sun_assumed"]["lat"] is not None


def test_sun_comes_from_the_document_or_is_marked_assumed():
    dr = _dr()
    sun, spec = dr.rules()["sun_assumed"], {"sun": {"date": "2026-03-21", "time": "15:00"}}
    for loc, want in (((-6.9, 107.6), "document"), (None, "assumed")):
        port = FakePort(sun=loc)
        info = dr.setup_sun(port, spec, dr.rules())
        assert info["source"] == want and port.sun_set[0].hour == 15
        assert port.sun_set[1:] == ((-6.9, 107.6) if loc else (sun["lat"], sun["lon"]))


def test_render_passes_writes_one_png_per_pass_and_one_mask_per_material(tmp_path):
    dr, port = _dr(), FakePort()
    spec = {"sun": {"date": "2026-03-21", "time": "15:00"}, "materials": {"Teak": "timber", "Slab": "concrete", "Kaca": "glass"}}
    out = dr.render_passes(port, PAR, spec, WINDOW, tmp_path / "v", scale=100)
    names = [p["name"] for p in out["passes"]]
    assert names == ["shadow", "ao_or_shade", "depth", "mask_concrete", "mask_glass", "mask_timber"]
    for p in out["passes"]:
        assert p["source"] == "rhino" and p["px"] == [1160, 1520] and p["path"].endswith(f"-{p['name']}.png")
        assert p["corners_mm"] == [[10, 20], [300, 20], [300, 400], [10, 400]]
    assert out["sun"]["source"] == "assumed" and out["px_per_mm"] == PPM
    assert all(s["px"] == [1160, 1520] for s in port.shots)


def _handoff(files):                                # noqa: F811
    ho = importlib.import_module("handoff")
    dr = _dr()
    out = dr.render_passes(FakePort(), PAR, {"materials": {"Teak": "timber"}}, ANCHORS["bbox_mm"], files[0] / "v", scale=100)
    for p in out["passes"]:
        open(p["path"], "wb").write(b"png")
    return ho, ho.build(copy.deepcopy(ANCHORS), files[0] / "s.pdf", files[1], raster=out)


def test_handoff_records_passes_and_the_checker_accepts_them(files):
    ho, h = _handoff(files)
    assert h["raster_passes"][0]["name"] == "shadow" and h["sun"]["source"] == "assumed"
    assert ho.check(h) == []


@pytest.mark.parametrize("edit,match", [
    (lambda h: h["raster_passes"][0].update(corners_mm=[[0, 0], [5, 0], [5, 5], [0, 5]]), "drawing window"),
    (lambda h: h["raster_passes"][1].update(px=[100, 100]), "pixel size"),
    (lambda h: h["raster_passes"][0].update(source="affinity"), "source"),
    (lambda h: h["raster_passes"][0].update(path="gone.png"), "not found"),
    (lambda h: h.pop("sun"), "sun"),
])
def test_checker_refuses_passes_off_the_drawing_window(files, edit, match):
    ho, h = _handoff(files)
    edit(h)
    assert any(match in f for f in ho.check(h))


def test_two_frames_on_white_and_black_give_exact_alpha_and_colour():
    dr = _dr()
    # BGRA: opaque red, half-transparent grey (c=100, a=0.5), empty background
    red = bytes([0, 0, 200, 255])
    half_w = bytes([int(100 * .5 + 255 * .5)] * 3 + [255]) ; half_k = bytes([50, 50, 50, 255])
    empty_w, empty_k = bytes([255, 255, 255, 255]), bytes([0, 0, 0, 255])
    out = dr.merge_alpha(red + half_w + empty_w, red + half_k + empty_k)
    assert out[0:4] == red and abs(out[7] - 127) <= 1 and abs(out[4] - 100) <= 2 and out[8:12] == bytes([0, 0, 0, 0])
    assert dr.with_alpha(bytes([9, 9, 9, 255] * 2), bytes([0, 0, 0, 7, 0, 0, 0, 0]))[3::4] == bytes([7, 0])
