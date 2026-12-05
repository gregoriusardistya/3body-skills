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

    def wall(o, d, dist):  # a wall 5 m in front of the eye blocks every ray
        return 5.0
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
    assert len(calls) == 9 and share == pytest.approx(3 / 9, abs=1e-4)


def test_context_plan_never_touches_subject_layers():
    roles = {"Gereja::Dinding": "subject", "Neighborhood::Kontur": "context", "Notes": "ignore"}
    assert be.context_plan(roles, "muted") == {"muted": ["Neighborhood::Kontur"], "hidden": []}
    assert be.context_plan(roles, "hidden") == {"muted": [], "hidden": ["Neighborhood::Kontur"]}
    assert be.context_plan(roles, "keep") == {"muted": [], "hidden": []}
    with pytest.raises(ValueError):
        be.context_plan(roles, "loud")


def test_muted_material_is_lighter_and_less_saturated():
    data = rs.load_data()
    cm = data["framing"]["presentation"]["context_muted"]
    src = data["materials"][cm["material"]]
    out = be.muted_pbr(src, cm["saturation"])
    h0, s0, v0 = colorsys.rgb_to_hsv(*be.hex_rgb(src["base_color"]))
    h1, s1, v1 = colorsys.rgb_to_hsv(*be.hex_rgb(out["base_color"]))
    assert s1 <= s0 * cm["saturation"] + 1e-3 and v1 >= 0.7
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
            "blocked": 0.11, "check_faults": [], "frame": {"eye": [1, 2, 3]}, "light": {"sun": {}}}


LOOK = {"luma_median": 0.45, "contrast": 0.6, "saturation": 0.2, "kelvin": 5600, "subject_fill": 0.4,
        "sky_share": 0.3, "warmth": 0.01, "size": [480, 320]}


def test_short_trace_schema_and_size():
    s = be.short_trace([full_trace()], [LOOK], wall_s=12.34)
    assert set(s) == {"ok", "wall_seconds", "reused_import", "context_style", "views", "warnings"}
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
