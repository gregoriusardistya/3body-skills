"""S1a 3body-render: project profile, probe, project.resolve, data overlay loader, framing.json."""
import copy
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import project as pj  # noqa: E402
import render_spec as rs  # noqa: E402

SITE = "Site::Massa"


def _objects():
    """A 150 x 70 m site (20 small objects) and one 480 m contour terrain on Neighborhood::Kontur."""
    objs = [(SITE, (x, y, 0, x + 8, y + 6, 9)) for x in range(0, 150, 30) for y in range(0, 70, 18)]
    objs.append(("Site::Jalan", (0, 0, 0, 150, 70, 0.2)))
    objs.append(("Neighborhood::Kontur", (-165, -205, -10, 315, 275, 20)))
    return objs


@pytest.fixture
def model(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    src = tmp_path / "site.3dm"
    src.write_bytes(b"model v1")
    glb = tmp_path / "_render-3body" / "site.glb"
    glb.parent.mkdir()
    glb.write_bytes(b"glb")
    probe = pj.build_probe(_objects(), units="Meters", up="Z", north_deg=0.0, location=None,
                           source=str(src), sha=pj.sha256(src))
    pj.write_probe(glb, probe)
    return glb


def _profile(glb, **kw):
    (glb.parent / "project.json").write_text(json.dumps(kw), encoding="utf-8")


def test_probe_has_layer_facts_and_no_decisions(model):
    p = json.loads(pj.probe_path(model).read_text(encoding="utf-8"))
    lay = p["layers"]["Neighborhood::Kontur"]
    assert lay["count"] == 1 and lay["box"] == [-165, -205, -10, 315, 275, 20]
    assert lay["area"] == pytest.approx(480 * 480)
    assert p["layers"][SITE]["count"] == 20
    assert {"units", "up", "north_deg", "location", "source", "model_sha256"} <= set(p)
    assert "context" not in p and "subject" not in p


def test_no_context_declared_gives_suggestion_and_all_subject(model):
    ctx = pj.resolve(model)
    assert ctx["suggestion"]["context"] == ["Neighborhood::Kontur"]
    assert "framing_warning" in ctx["warnings"]
    assert set(ctx["roles"].values()) == {"subject"}  # fail safe: a suggestion is never a decision
    assert ctx["location"] is None and ctx["purpose"] == "presentation"


def test_declared_context_leaves_the_subject_box_on_the_site(model):
    _profile(model, context=["Neighborhood::*"], ignore=["Tmp*"], north_deg=12, purpose="design-check")
    ctx = pj.resolve(model)
    assert ctx["roles"]["Neighborhood::Kontur"] == "context"
    x0, y0, _, x1, y1, _ = ctx["subject_box"]
    assert x0 >= 0 and y0 >= 0 and x1 <= 150 and y1 <= 70
    assert ctx["context_box"][0] == -165
    assert ctx["suggestion"] is None and ctx["warnings"] == []
    assert ctx["north_deg"] == 12 and ctx["purpose"] == "design-check"


def test_a_new_unclassified_layer_is_subject(model):
    _profile(model, context=["Neighborhood::*"])
    p = json.loads(pj.probe_path(model).read_text(encoding="utf-8"))
    p["layers"]["Baru::Menara"] = {"box": [10, 10, 0, 12, 12, 40], "area": 4, "count": 1,
                                   "objects": [[10, 10, 0, 12, 12, 40]]}
    pj.probe_path(model).write_text(json.dumps(p), encoding="utf-8")
    ctx = pj.resolve(model)
    assert ctx["roles"]["Baru::Menara"] == "subject"
    assert ctx["subject_box"][5] == 40


def test_ignore_layers_are_out_of_both_boxes(model):
    _profile(model, context=["Neighborhood::*"], ignore=["Site::Jalan"])
    ctx = pj.resolve(model)
    assert ctx["roles"]["Site::Jalan"] == "ignore"
    assert ctx["subject_box"][5] == 9 and ctx["subject_box"][2] == 0


def test_trim_drops_a_stray_far_object(model):
    p = json.loads(pj.probe_path(model).read_text(encoding="utf-8"))
    p["layers"][SITE]["objects"].append([5000, 5000, 0, 5001, 5001, 1])
    pj.probe_path(model).write_text(json.dumps(p), encoding="utf-8")
    _profile(model, context=["Neighborhood::*"])
    assert pj.resolve(model)["subject_box"][3] <= 150


def test_stale_sha_warns(model, tmp_path):
    (tmp_path / "site.3dm").write_bytes(b"model v2")
    assert "probe_stale" in pj.resolve(model)["warnings"]


def test_missing_probe_warns_and_has_no_boxes(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    glb = tmp_path / "x.glb"
    glb.write_bytes(b"g")
    ctx = pj.resolve(glb)
    assert "probe_missing" in ctx["warnings"] and ctx["subject_box"] is None


def test_spec_overrides_the_profile(model):
    _profile(model, context=["Neighborhood::*"], location={"lat": -6.8, "lon": 107.6, "elevation_m": 1200})
    spec = {"purpose": "design-check", "project": {"context": [], "location": {"lat": 1.0, "lon": 2.0, "elevation_m": 0}}}
    ctx = pj.resolve(model, spec)
    assert ctx["purpose"] == "design-check" and ctx["location"]["lat"] == 1.0
    assert ctx["suggestion"]["context"] == ["Neighborhood::Kontur"]  # spec emptied context


def test_bad_profile_keys_fail():
    assert pj.check_project({"context": "x"}) and pj.check_project({"colour": 1})
    assert pj.check_project({"location": {"lat": 99, "lon": 0}})
    assert pj.check_project({"context": ["A::*"], "north_deg": 10, "location": {"lat": 0, "lon": 0}}) == []


# data loader: plugin -> user overlay -> project profile
def test_overlay_and_project_merge(tmp_path, monkeypatch):
    local = tmp_path / "local" / "3body"
    local.mkdir(parents=True)
    (local / "framing.json").write_text(json.dumps({"presentation": {"lens_mm": 50}}), encoding="utf-8")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    d = rs.load_data()
    assert d["framing"]["presentation"]["lens_mm"] == 50
    assert d["framing"]["presentation"]["eye_height_m"] == 1.6  # deep merge keeps the rest
    d = rs.load_data(project={"data": {"framing": {"presentation": {"lens_mm": 28}}}})
    assert d["framing"]["presentation"]["lens_mm"] == 28


def test_framing_schema():
    f = json.loads((SCRIPTS.parent / "data" / "framing.json").read_text(encoding="utf-8"))
    presets = {k: v for k, v in f.items() if not k.startswith("_")}
    assert set(presets) == {"presentation", "design-check"}
    for p in presets.values():
        assert set(p) == {"eye_height_m", "lens_mm", "lens_fallback_mm", "margin", "aerial_deg", "sun_elev_deg",
                          "sun_to_facade_deg", "context_style", "context_muted", "preview", "fill",
                          "fallback", "luma_band", "dicing"}
        assert 0.3 <= p["eye_height_m"] <= 50 and p["lens_fallback_mm"] < p["lens_mm"]
        assert 0 < p["margin"][0] < p["margin"][1] < 1 and 0 < p["fill"][0] < p["fill"][1] < 1
        assert 0 < p["aerial_deg"] < 90 and p["context_style"] in ("muted", "keep", "hidden")
        assert p["sun_elev_deg"] is None or 0 < p["sun_elev_deg"][0] < p["sun_elev_deg"][1] < 90
        assert set(p["preview"]) == {"width", "samples"}


# render_spec accepts purpose and project
def _spec(tmp_path):
    m = tmp_path / "m.glb"
    m.write_bytes(b"x")
    return {"engine": "blender", "model": str(m), "output": {"dir": str(tmp_path), "width": 800, "height": 600},
            "views": [{"name": "a", "camera": {"source": "named_view", "name": "A"}}], "mood": "overcast"}


def test_spec_purpose_and_project(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    s = _spec(tmp_path)
    assert rs.check({**s, "purpose": "design-check", "project": {"context": ["N::*"]}}) == []
    assert rs.check({**s, "purpose": "poster"})
    assert rs.check({**s, "project": {"north": 3}})


def test_sha256_reads_a_file_once_while_it_is_unchanged(tmp_path, monkeypatch):
    f = tmp_path / "m.glb"
    f.write_bytes(b"one")
    first = pj.sha256(f)
    monkeypatch.setattr(pj.hashlib, "sha256", lambda: (_ for _ in ()).throw(AssertionError("read again")))
    assert pj.sha256(f) == first  # same size and mtime: no second read
    monkeypatch.undo()
    f.write_bytes(b"two!")
    assert pj.sha256(f) != first
