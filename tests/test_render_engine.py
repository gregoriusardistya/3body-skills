"""S3a 3body-render: Blender engine seam (blender_engine.py) without Blender: clear() sampling,
context style mapping, import reuse, the wait loop and the short trace."""
import colorsys
import json
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "3body-render"
sys.path.insert(0, str(SKILL / "scripts"))
import blender_engine as be  # noqa: E402
import render_spec as rs  # noqa: E402

BOX = [0, 0, 0, 20, 10, 8]
EYE, TGT = [10, -60, 1.6], [10, 5, 4]


def test_nine_sample_points_lie_in_the_subject_box():
    pts = be.sample_points(BOX, EYE, TGT)
    assert len(pts) == 9
    for p in pts:
        assert all(BOX[i] <= p[i] <= BOX[i + 3] for i in range(3))
    assert len({tuple(round(c, 6) for c in p) for p in pts}) == 9


def test_clear_counts_hits_before_the_sample_point():
    def none(o, d, dist):
        return None
    assert be.make_clear(BOX, none)(EYE, TGT) == 0.0

    def wall(o, d, dist):  # a wall 5 m in front of the eye blocks every view ray (not the rays down)
        return 5.0 if d[2] > -0.99 else None
    assert be.make_clear(BOX, wall)(EYE, TGT) == 1.0

    def far(o, d, dist):  # a hit at the sample point itself (the subject face) does not block
        return dist
    assert be.make_clear(BOX, far)(EYE, TGT) == 0.0


def test_clear_share_is_the_blocked_fraction():
    calls = []

    def left_half(o, d, dist):
        calls.append(d)
        return 3.0 if d[0] < -1e-9 else None  # only rays that lean to -x hit
    share = be.make_clear(BOX, left_half)(EYE, TGT)
    assert len([d for d in calls if d[2] > -0.99]) == 9 and share == pytest.approx(3 / 9, abs=1e-4)


def test_context_plan_never_touches_subject_layers():
    roles = {"Gereja::Dinding": "subject", "Neighborhood::Kontur": "context", "Notes": "ignore"}
    assert be.context_plan(roles, "muted") == {"muted": ["Neighborhood::Kontur"], "hidden": []}
    assert be.context_plan(roles, "hidden") == {"muted": [], "hidden": ["Neighborhood::Kontur"]}
    assert be.context_plan(roles, "keep") == {"muted": [], "hidden": []}
    with pytest.raises(ValueError):
        be.context_plan(roles, "loud")


def test_muted_material_is_mid_grey_and_less_saturated():
    data = rs.load_data()
    cm = data["framing"]["presentation"]["context_muted"]
    src = data["materials"][cm["material"]]
    out = be.muted_pbr(src, cm["saturation"], cm["value"])
    h0, s0, v0 = colorsys.rgb_to_hsv(*be.hex_rgb(src["base_color"]))
    h1, s1, v1 = colorsys.rgb_to_hsv(*be.hex_rgb(out["base_color"]))
    assert s1 <= s0 * cm["saturation"] + 1e-3 and v1 == pytest.approx(cm["value"], abs=0.01)
    assert out["roughness"] == src["roughness"] and out is not src


def test_every_purpose_names_a_context_style_and_muted_material():
    data = rs.load_data()
    for name, fr in data["framing"].items():
        assert fr["context_style"] in be.CONTEXT_STYLES, name
        assert fr["context_muted"]["material"] in data["materials"], name
        assert 0 <= fr["context_muted"]["saturation"] <= 1, name


def test_import_is_reused_only_for_the_same_model_bytes():
    k1 = be.import_key("a/gereja5.glb", "ab" * 32)
    assert be.import_key("b/gereja5.glb", "ab" * 32) == k1  # same bytes, other folder: reuse
    assert be.import_key("a/gereja5.glb", "cd" * 32) != k1
    assert be.reuse(["Collection", k1], k1) and not be.reuse(["Collection"], k1)


def test_wait_returns_when_every_trace_is_new(tmp_path):
    t = [tmp_path / "a.trace.json", tmp_path / "b.trace.json"]
    clock = {"now": 100.0}

    def sleep(s):
        clock["now"] += s
        if clock["now"] >= 104:
            for p in t:
                p.write_text("{}")

    r = be.wait_traces(t, since=0, timeout_s=60, sleep=sleep, now=lambda: clock["now"], poll_s=2)
    assert r == {"done": [str(p) for p in t], "timed_out": False}


def test_wait_times_out_without_a_new_trace(tmp_path):
    old = tmp_path / "a.trace.json"
    old.write_text("{}")
    clock = {"now": 10.0 ** 10}  # the file is older than since
    r = be.wait_traces([old], since=clock["now"], timeout_s=30, sleep=lambda s: clock.__setitem__("now", clock["now"] + s),
                       now=lambda: clock["now"], poll_s=10)
    assert r["timed_out"] and r["done"] == []


def full_trace(device="GPU"):
    return {"spec": {"big": "x" * 5000}, "view": "eye", "image": "C:/out/round1.png", "device": device,
            "compute_type": "OPTIX" if device == "GPU" else "NONE", "gpu_names": ["RTX"], "samples": 32,
            "render_seconds": 4.2, "check_ok": True, "mean_luminance": 120.0, "black_clip": 0.0,
            "white_clip": 0.01, "vertical_drift_px": 0.0, "reused_import": True, "context_style": "muted",
            "blocked": 0.11, "check_faults": [], "frame": {"eye": [1, 2, 3]}, "light": {"sun": {}},
            "timing": {"hash": 0.0, "import_or_reuse": 0.2, "bvh": 1.1, "setup": 2.0, "render": 4.2, "check": 0.3}}


LOOK = {"luma_median": 0.45, "contrast": 0.6, "saturation": 0.2, "kelvin": 5600, "subject_fill": 0.4,
        "sky_share": 0.3, "warmth": 0.01, "size": [480, 320]}


def test_short_trace_schema_and_size():
    s = be.short_trace([full_trace()], [LOOK], wall_s=12.34)
    assert set(s) == {"ok", "wall_seconds", "reused_import", "context_style", "timing", "views", "warnings"}
    assert set(s["timing"]) == set(be.TIMING_KEYS)
    v = s["views"][0]
    assert set(v) >= {"view", "image", "device", "compute_type", "samples", "seconds", "check_ok", "faults", "blocked", "look"}
    assert v["device"] == "GPU" and s["ok"] and s["reused_import"] is True and s["warnings"] == []
    assert set(v["look"]) <= set(be.LOOK_KEYS)
    assert len(json.dumps(s)) < 1200  # about 300 tokens


def test_short_trace_flags_cpu_timeout_and_missing_look():
    t = {**full_trace("CPU"), "check_ok": False, "check_faults": ["too bright"], "warnings": ["blocked_view"]}
    s = be.short_trace([t], [None], wall_s=1, timed_out=True)
    assert not s["ok"] and {"cpu_render", "timed_out", "blocked_view"} <= set(s["warnings"])
    assert s["views"][0]["faults"] == ["too bright"]
    assert s["views"][0]["look"] is None


def test_context_muted_value_is_mid_grey():
    data = rs.load_data()
    for name, fr in data["framing"].items():
        if name.startswith("_"):
            continue
        assert 0.4 <= fr["context_muted"]["value"] <= 0.6, name
        lo, hi = fr["luma_band"]
        assert 0.12 < lo < hi < 0.75, name  # inside the render_check mean luminance limits


@pytest.mark.parametrize("median,sign", [(0.82, -1), (0.1, 1), (0.45, 0)])
def test_trim_moves_the_median_toward_the_band(median, sign):
    ev = be.trim_ev(median, [0.3, 0.6])
    assert (ev > 0) - (ev < 0) == sign and abs(ev) <= be.TRIM_CAP_EV


def test_clock_adds_laps_per_key():
    t = iter([0.0, 1.0, 3.0, 3.5, 9.0, 9.2])
    c = be.Clock(now=lambda: next(t))
    c.lap("hash"), c.lap("setup"), c.lap("hash"), c.lap(None), c.lap("hash")
    assert c.t == {"hash": 1.7, "setup": 2.0}  # the 5.5 s without a key is not counted


def test_reframe_aerial_fallback_drops_the_eye_height():
    data = rs.load_data()
    box = [0, 0, 0, 150, 70, 12]
    ctx = {"subject_box": box, "context_box": [-165, -205, -10, 315, 275, 30], "north_deg": 0.0,
           "location": {"lat": -6.9}}
    spec = {"purpose": "presentation", "views": [{"name": "hero", "vertical_correction": True, "camera": {
        "source": "explicit", "eye": [75, -60, 1.6], "target": [75, 35, 6], "lens_mm": 35, "eye_height_m": 1.6}}]}
    out = be.reframe(spec, ctx, data, lambda e, t: 0.9, lambda x, y: 0.0)["hero"]
    cam = spec["views"][0]["camera"]
    assert out["hero_fallback"] == "aerial" and "eye_height_m" not in cam
    assert spec["views"][0]["vertical_correction"] is False
    assert out["fill_band"] == data["framing"]["presentation"]["fill"] and out["fill"] > 0


def test_reframe_lifts_a_raised_eye_from_the_ground():
    data = rs.load_data()
    box = [0, 0, 0, 150, 70, 12]
    ctx = {"subject_box": box, "context_box": [-165, -205, -10, 315, 275, 30], "north_deg": 0.0,
           "location": {"lat": -6.9}}
    seen = []

    def clear(e, t):
        seen.append(e[2])
        return 0.9 if e[2] < 10 + 3 else 0.0  # the ground is at 10 m: 1.6 m eyes are blocked, 4 m clears

    spec = {"purpose": "presentation", "views": [{"name": "hero", "vertical_correction": True, "camera": {
        "source": "explicit", "eye": [75, -60, 1.6], "target": [75, 35, 6], "lens_mm": 35, "eye_height_m": 1.6}}]}
    out = be.reframe(spec, ctx, data, clear, lambda x, y: 10.0)["hero"]
    assert out["hero_fallback"] == "raised_eye" and spec["views"][0]["camera"]["eye_height_m"] == 4
    assert seen[0] == pytest.approx(11.6) and out["blocked"] == 0.0


def test_clear_drops_samples_buried_under_context():
    pts = be.sample_points(BOX, EYE, TGT)
    buried = {tuple(round(v, 6) for v in p) for p in pts[:5]}  # terrain lies over 5 of the 9 points

    def cast(o, d, dist):
        end = tuple(round(o[i] + d[i] * dist, 6) for i in range(3))
        return 1.0 if end in buried else None
    assert be.make_clear(BOX, cast)(EYE, TGT) == 0.0  # S3b live: 5/9 blocked at every eye before this rule
    assert be.make_clear(BOX, lambda o, d, dist: 1.0)(EYE, TGT) == 1.0  # every point buried: nothing to see


def test_a_black_read_never_trims_the_exposure():
    assert be.trim_ev(0.0, [0.3, 0.6]) == 0.0
