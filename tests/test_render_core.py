"""R2 3body-render: engine-free maths every backend shares (sun, two-point camera, lights, materials)."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import render_core as rc  # noqa: E402
import render_spec as rs  # noqa: E402


@pytest.mark.parametrize("t,lo,hi", [("2026-12-02T12:00", 70, 90), ("2026-12-02T06:00", -5, 20),
                                     ("2026-12-02T18:30", -15, 5), ("2026-12-02T00:00", -90, -40)])
def test_sun_elevation_bandung(t, lo, hi):
    el, _ = rc.sun_position(-6.83, 107.62, t, 7)
    assert lo <= el <= hi


def test_sun_azimuth_morning_east_evening_west():
    _, am = rc.sun_position(-6.83, 107.62, "2026-12-02T07:00", 7)
    _, pm = rc.sun_position(-6.83, 107.62, "2026-12-02T17:00", 7)
    assert 60 <= am <= 130 and 230 <= pm <= 300


def test_sun_equinox_noon_greenwich_is_overhead():
    el, _ = rc.sun_position(0.0, 0.0, "2026-03-20T12:07", 0)
    assert el > 88


def test_sun_property_range():
    for h in range(24):
        for lat in (-60, -6.8, 0, 35, 70):
            el, az = rc.sun_position(lat, 107, f"2026-06-21T{h:02d}:00", 7)
            assert -90 <= el <= 90 and 0 <= az < 360


def test_two_point_camera_keeps_eye_and_levels_target():
    cam = {"source": "explicit", "eye": [0, 0, 1.6], "target": [20, 0, 6.6], "lens_mm": 24}
    f = rc.camera_frame(cam, aspect=1.5, vertical_correction=True)
    assert f["eye"] == [0, 0, 1.6] and f["target"][2] == pytest.approx(1.6)
    tan_half_h = 18 / 24 / 1.5
    assert f["shift_y"] == pytest.approx((5 / 20) / tan_half_h)


def test_camera_without_correction_is_untouched():
    cam = {"source": "explicit", "eye": [0, 0, 1.6], "target": [20, 0, 6.6], "lens_mm": 24}
    f = rc.camera_frame(cam, aspect=1.5, vertical_correction=False)
    assert f["target"] == [20, 0, 6.6] and f["shift_y"] == 0


def test_camera_straight_down_cannot_be_corrected():
    cam = {"source": "explicit", "eye": [0, 0, 50], "target": [0, 0, 0], "lens_mm": 24}
    with pytest.raises(ValueError):
        rc.camera_frame(cam, aspect=1.5, vertical_correction=True)


def test_lights_from_preset_and_from_sun_override():
    data = rs.load_data()
    base = rc.lights({"mood": "golden-hour"}, data)
    assert base["sun"]["elevation_deg"] == 8 and base["sky"] == "sun"
    spec = {"mood": "golden-hour", "sun": {"lat": -6.83, "lon": 107.62, "datetime": "2026-12-02T12:00", "tz": 7}}
    over = rc.lights(spec, data)
    assert over["sun"]["elevation_deg"] > 70 and over["sun"]["kelvin"] == 3200
    assert rc.lights({"mood": "overcast"}, data)["sun"] is None


def test_material_plan_maps_layers_and_studio_forces_clay():
    data = rs.load_data()
    spec = {"mood": "clear-noon", "materials": {"Dinding": "plaster-white", "Kaca": "glass-clear"}}
    plan = rc.material_plan(spec, data)
    assert plan["Dinding"]["roughness"] == 0.8 and plan["Kaca"]["transmission"] == 1.0
    studio = rc.material_plan({**spec, "mood": "white-studio"}, data)
    assert set(studio) == {"*"} and studio["*"] == data["materials"]["clay"]
    assert {k for k in rc.material_plan({"mood": "clear-noon", "materials": {}}, data)
            if not k.startswith(rc.GENERATED)} == set()
    assert rc.material_for_layer(rc.material_plan({"mood": "clear-noon", "materials": {}}, data), "Any|1") is None  # keeps imported material


def test_hex_to_rgb():
    assert rc.hex_rgb("#ff8000") == pytest.approx((1.0, 128 / 255, 0.0))


def test_vertical_error_detects_tilt():
    assert rc.vertical_error_px([(100, 400), (100.4, 50)]) == pytest.approx(0.4)
    assert rc.vertical_error_px([(100, 400), (130, 50)]) == pytest.approx(30)


def test_trace_is_reproducible(tmp_path):
    m = tmp_path / "m.3dm"
    m.write_bytes(b"abc")
    t1 = rc.trace({"model": str(m), "mood": "overcast"}, engine_version="8.x", extra={"a": 1})
    t2 = rc.trace({"model": str(m), "mood": "overcast"}, engine_version="8.x", extra={"a": 1})
    assert t1["model_sha256"] == t2["model_sha256"] and t1["spec"] == t2["spec"]
    assert len(t1["model_sha256"]) == 64 and "time" in t1


def test_kelvin_rgb_warm_and_cool():
    warm, day, cool = rc.kelvin_rgb(3200), rc.kelvin_rgb(6500), rc.kelvin_rgb(9000)
    assert warm[0] == 1.0 and warm[2] < 0.75 and day[0] > 0.95 and day[2] > 0.95 and cool[2] == 1.0 and cool[0] < 0.9


def test_shift_fraction_matches_sensor_geometry():
    # 24 mm, aspect 1.5: target 5 m up at 20 m = shift_y 0.5 half-heights = 6 mm on a 36 mm sensor.
    f = rc.camera_frame({"eye": [0, 0, 0], "target": [20, 0, 5], "lens_mm": 24}, 1.5)
    assert rc.shift_as_sensor_fraction(f["shift_y"], 1.5) * 36 == pytest.approx(24 * 0.25)


def test_compute_type_prefers_optix_then_cuda():
    assert rc.pick_compute_type(["NONE", "CUDA", "OPTIX"]) == "OPTIX"
    assert rc.pick_compute_type(["CUDA", "HIP"]) == "CUDA"
    assert rc.pick_compute_type(["METAL", "ONEAPI"]) == "ONEAPI"
    assert rc.pick_compute_type(["NONE"]) is None and rc.pick_compute_type([]) is None


def _out_spec(tmp_path, quality, **out):
    return {"quality": quality, "output": {"dir": str(tmp_path), **out}, "views": [{"name": "v"}]}


def test_preview_goes_to_round_n_and_final_to_final_tag(tmp_path):
    assert rc.output_path(_out_spec(tmp_path, "preview", round=10), "v") == tmp_path / "round10.png"
    assert rc.output_path(_out_spec(tmp_path, "final", tag="r10"), "v") == tmp_path / "final-r10.png"
    assert rc.output_path(_out_spec(tmp_path, "preview"), "v") == tmp_path / "preview-v.png"
    assert rc.output_path(_out_spec(tmp_path, "final"), "v") == tmp_path / "final-v.png"
    two = _out_spec(tmp_path, "preview", round=3)
    two["views"].append({"name": "w"})
    assert rc.output_path(two, "w") == tmp_path / "round3-w.png"


def test_a_render_never_writes_over_a_final(tmp_path):
    (tmp_path / "final-r10.png").write_bytes(b"x")
    with pytest.raises(FileExistsError):
        rc.output_path(_out_spec(tmp_path, "final", tag="r10"), "v")
    (tmp_path / "round10.png").write_bytes(b"x")  # a preview may replace a preview of the same round
    assert rc.output_path(_out_spec(tmp_path, "preview", round=10), "v").name == "round10.png"


@pytest.mark.parametrize("quality,out,fault", [("preview", {"tag": "r1"}, "output.tag"), ("final", {"round": 2}, "output.round"),
                                               ("preview", {"round": -1}, "output.round"), ("final", {"tag": "R 1/x"}, "output.tag")])
def test_spec_refuses_a_preview_with_a_final_name(tmp_path, quality, out, fault):
    m = tmp_path / "m.glb"
    m.write_bytes(b"x")
    spec = {"engine": "blender", "model": str(m), "mood": "overcast", "quality": quality,
            "output": {"dir": str(tmp_path), "width": 800, "height": 800, **out},
            "views": [{"name": "v", "camera": {"source": "explicit", "eye": [0, -20, 2], "target": [0, 0, 2], "lens": "natural-35"}}]}
    assert any(fault in f for f in rs.check(spec))


def test_trace_uses_the_given_hash_without_reading_the_model(tmp_path, monkeypatch):
    m = tmp_path / "m.glb"
    m.write_bytes(b"x")
    monkeypatch.setattr(Path, "read_bytes", lambda self: (_ for _ in ()).throw(AssertionError("model read")))
    assert rc.trace({"model": str(m)}, "5.3", sha="ab" * 32)["model_sha256"] == "ab" * 32
