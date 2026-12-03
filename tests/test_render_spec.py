"""R1 3body-render: render_spec.json is checked before any engine runs; presets live in data, not code."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import render_spec as rs  # noqa: E402


@pytest.fixture
def spec(tmp_path):
    model = tmp_path / "rumah.3dm"
    model.write_bytes(b"x")
    return {"version": 1, "engine": "rhino", "model": str(model),
            "output": {"dir": str(tmp_path / "out"), "width": 3000, "height": 2000},
            "views": [{"name": "eksterior-01", "camera": {"source": "named_view", "name": "Eks 01"}},
                      {"name": "interior-01", "camera": {"source": "explicit", "eye": [0, 0, 1.6],
                                                         "target": [5, 0, 1.6], "lens": "wide-24"}}],
            "mood": "overcast", "materials": {"Dinding": "plaster-white"}, "extras": []}


def faults(s):
    return rs.check(copy.deepcopy(s))


def test_valid_spec_has_no_faults(spec):
    assert faults(spec) == []


def test_data_files_are_well_formed():
    d = rs.load_data()
    assert {"moods", "materials", "lenses", "extras"} <= set(d)
    assert "overcast" in d["moods"] and "clay" in d["materials"] and "wide-24" in d["lenses"]
    for k, m in d["materials"].items():
        assert 0 <= m["roughness"] <= 1 and m["base_color"].startswith("#"), k
    for k, l in d["lenses"].items():
        assert 10 <= l["mm"] <= 200, k


@pytest.mark.parametrize("engine", ["vray", "", None])
def test_unknown_engine_refused(spec, engine):
    spec["engine"] = engine
    assert any("engine" in f for f in faults(spec))


def test_both_engines_accepted(spec):
    spec["engine"] = "blender"
    assert faults(spec) == []


def test_missing_model_refused(spec):
    spec["model"] = spec["model"] + ".hilang.3dm"
    assert any("model" in f for f in faults(spec))


def test_rhino_needs_3dm(spec, tmp_path):
    glb = tmp_path / "m.glb"
    glb.write_bytes(b"x")
    spec["model"] = str(glb)
    assert any(".3dm" in f for f in faults(spec))
    spec["engine"] = "blender"
    assert faults(spec) == []


def test_camera_without_source_refused(spec):
    spec["views"][0]["camera"] = {"eye": [0, 0, 1.6]}
    assert any("camera" in f and "source" in f for f in faults(spec))


def test_named_view_needs_name(spec):
    del spec["views"][0]["camera"]["name"]
    assert any("named_view" in f for f in faults(spec))


def test_explicit_camera_eye_equals_target_refused(spec):
    spec["views"][1]["camera"]["target"] = [0, 0, 1.6]
    assert any("eye" in f and "target" in f for f in faults(spec))


def test_unknown_lens_and_out_of_range_mm_refused(spec):
    spec["views"][1]["camera"]["lens"] = "fisheye-8"
    assert any("lens" in f for f in faults(spec))
    del spec["views"][1]["camera"]["lens"]
    spec["views"][1]["camera"]["lens_mm"] = 4
    assert any("lens_mm" in f for f in faults(spec))


def test_no_views_or_duplicate_names_refused(spec):
    s2 = copy.deepcopy(spec)
    s2["views"] = []
    assert any("views" in f for f in faults(s2))
    spec["views"][1]["name"] = "eksterior-01"
    assert any("duplicate" in f for f in faults(spec))


def test_unknown_mood_refused(spec):
    spec["mood"] = "dramatis-banget"
    assert any("mood" in f for f in faults(spec))


@pytest.mark.parametrize("sun,word", [({"lat": 95, "lon": 107, "datetime": "2026-12-02T16:30", "tz": 7}, "lat"),
                                      ({"lat": -6.9, "lon": 200, "datetime": "2026-12-02T16:30", "tz": 7}, "lon"),
                                      ({"lat": -6.9, "lon": 107, "datetime": "besok sore", "tz": 7}, "datetime")])
def test_bad_sun_override_refused(spec, sun, word):
    spec["sun"] = sun
    assert any(word in f for f in faults(spec))


def test_good_sun_override_accepted(spec):
    spec["sun"] = {"lat": -6.9, "lon": 107.6, "datetime": "2026-12-02T16:30", "tz": 7}
    assert faults(spec) == []


def test_foreign_material_refused(spec):
    spec["materials"]["Atap"] = "unobtainium"
    assert any("unobtainium" in f for f in faults(spec))


def test_extras_must_be_known_words(spec):
    spec["extras"] = ["trees", "naga"]
    f = faults(spec)
    assert any("naga" in x for x in f) and not any("'trees'" in x for x in f)


@pytest.mark.parametrize("key,val", [("width", 10), ("height", 99999), ("format", "bmp")])
def test_bad_output_refused(spec, key, val):
    spec["output"][key] = val
    assert any(key in f for f in faults(spec))


def test_normalize_fills_defaults_and_is_idempotent(spec):
    n = rs.normalize(copy.deepcopy(spec))
    assert n["quality"] == "preview" and n["output"]["format"] == "png"
    assert all(v["vertical_correction"] is True for v in n["views"])
    assert n["views"][1]["camera"]["lens_mm"] == rs.load_data()["lenses"]["wide-24"]["mm"]
    assert rs.normalize(copy.deepcopy(n)) == n


def test_cli_exit_codes(spec, tmp_path):
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(spec), encoding="utf-8")
    spec["mood"] = "x"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(spec), encoding="utf-8")
    run = lambda p: subprocess.run([sys.executable, str(SCRIPTS / "render_spec.py"), "check", str(p)],
                                   capture_output=True, text=True)
    assert run(good).returncode == 0
    r = run(bad)
    assert r.returncode == 1 and "mood" in r.stdout


def test_eye_height_range(spec):
    spec["views"][1]["camera"]["eye_height_m"] = 1.6
    assert faults(spec) == []
    spec["views"][1]["camera"]["eye_height_m"] = 0
    assert any("eye_height_m" in f for f in faults(spec))


def test_assets_faults_reach_check(spec):
    spec["assets"] = {"hdri": "Bad Id"}
    assert any("assets id" in f for f in rs.check(spec))
