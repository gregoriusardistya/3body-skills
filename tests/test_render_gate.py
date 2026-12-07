"""Final gate (gate.py) and grade (grade.py): the skill rules are code that can refuse a final."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import blender_engine as be  # noqa: E402
import gate  # noqa: E402
import grade  # noqa: E402
import render_spec as rs  # noqa: E402


def picture(flat_from=0.9, seed=1):
    """Noisy colour picture 200x300 with a bright sky; rows below flat_from are one flat dark surface."""
    rng = np.random.default_rng(seed)
    a = np.empty((300, 200, 3))
    a[:] = rng.uniform(0.1, 0.7, (60, 40, 1)).repeat(5, 0).repeat(5, 1) * [1.0, 0.85, 0.7]
    a[:90] = 0.85
    a[int(300 * flat_from):] = 0.25
    return (a * 255).astype(np.uint8)


def spec(tmp, lens=35, eye_h=1.65, **extra):
    cam = {"source": "explicit", "eye": [10, 0, 0], "target": [0, 0, 6], "lens_mm": lens}
    if eye_h:
        cam["eye_height_m"] = eye_h
    return {"quality": "final", "mood": "golden-hour", "output": {"dir": str(tmp), "width": 200, "height": 300},
            "views": [{"name": "v", "camera": cam}], **extra}


def trace(s, eye=1.65, shift=0.31, north="spec"):
    return {"view": "v", "spec": {**s, "quality": "preview"}, "frame": {"lens_mm": s["views"][0]["camera"]["lens_mm"], "shift_y": shift},
            "vertical_drift_px": 0.0, "eye_above_ground_m": eye, "light": {"sun": {}, "north": {"source": north}}}


def bad(report):
    return {r["rule"] for r in report if not r["ok"]}


def write(tmp, s, img, n=1, **kw):
    Image.fromarray(img).save(tmp / f"round{n}.png")
    (tmp / f"round{n}.trace.json").write_text(json.dumps(trace(s, **kw)), encoding="utf-8")


def ready(tmp, **kw):
    Image.fromarray(picture(seed=2)).save(tmp / "ref.png")
    s = spec(tmp, reference=str(tmp / "ref.png"), **kw)
    s["approved_card"] = gate.card(s)["id"]
    return s


def test_round8_shape_fails_with_reasons(tmp_path):
    s = spec(tmp_path, lens=40, eye_h=None)
    r = gate.composition(picture(flat_from=0.66), trace(s, eye=None, north="assumption: model +Y is north"), s, "v")
    assert {"lens", "eye_height", "uniform_area", "north_source"} <= bad(r)
    assert next(x for x in r if x["rule"] == "uniform_area")["value"] > 0.25


def test_good_frame_passes_composition(tmp_path):
    s = spec(tmp_path)
    assert bad(gate.composition(picture(), trace(s), s, "v")) == set()


def test_horizon_at_centre_and_drift_fail(tmp_path):
    s = spec(tmp_path)
    t = {**trace(s, shift=0.0), "vertical_drift_px": 2.0}
    assert bad(gate.composition(picture(), t, s, "v")) == {"horizon_third", "vertical_drift"}


def test_kind_picks_lens_and_eye_rule(tmp_path):
    s = spec(tmp_path, lens=18, eye_h=None)
    s["views"][0]["kind"] = "interior"
    assert "lens" not in bad(gate.composition(picture(), trace(s, eye=1.65), s, "v"))
    s["views"][0]["kind"] = "aerial"
    assert not {"eye_height", "horizon_third"} & bad(gate.composition(picture(), trace(s, eye=30), s, "v"))


def test_tone_range_and_reference(tmp_path):
    assert bad(gate.tone(np.zeros((90, 60, 3), np.uint8), None)) >= {"white", "reference"}
    Image.fromarray(picture(seed=2)).save(tmp_path / "ref.png")
    r = gate.tone(picture(), str(tmp_path / "ref.png"))
    assert bad(r) == set() and "changes" in r[-1]


def test_final_needs_approved_card_and_preview(tmp_path):
    s = spec(tmp_path)
    assert {"card", "preview"} <= bad(gate.preflight(s)["rules"])
    s = ready(tmp_path)
    write(tmp_path, s, picture())
    assert gate.preflight(s)["ok"], bad(gate.preflight(s)["rules"])
    s["views"][0]["camera"]["lens_mm"] = 24  # approval and preview are stale
    assert {"card", "preview"} <= bad(gate.preflight(s)["rules"])


def test_latest_round_decides(tmp_path):
    s = ready(tmp_path)
    write(tmp_path, s, picture(), n=2)
    write(tmp_path, s, picture(flat_from=0.6), n=10)
    assert "uniform_area" in bad(gate.preflight(s)["rules"])


def test_first_preview_round_runs_the_spec_rules(tmp_path):
    s = {**spec(tmp_path, lens=40, eye_h=None), "quality": "preview", "sun": {"lat": -6.8}}
    r = gate.preflight(s)
    assert not r["ok"] and bad(r["rules"]) == {"lens", "eye_height", "reference", "north_source"}
    with pytest.raises(ValueError, match="gate_override"):
        gate.require(s)
    o = gate.preflight({**s, "gate_override": "massing study"})
    assert o["ok"] and o["override"] == "massing study" and bad(o["rules"])
    assert not gate.preflight({**s, "quality": "final", "gate_override": "x"})["ok"]  # a final has no override
    write(tmp_path, s, picture())  # a later round: round_report judges it
    assert gate.preflight(s) == {"ok": True, "rules": []}


def test_good_first_preview_passes(tmp_path):
    s = {**ready(tmp_path), "quality": "preview"}
    assert gate.preflight(s)["ok"], bad(gate.preflight(s)["rules"])


def test_noise_does_not_split_an_even_surface():
    rng = np.random.default_rng(3)
    a = picture(flat_from=0.6).astype(float)
    a[180:] += rng.normal(0, 10, a[180:].shape)  # render noise on the flat surface
    assert gate.uniform_area(a.clip(0, 255).astype(np.uint8)) > 0.3


def darker(img):
    a = img.copy()
    a[100:200] = (a[100:200] * 0.5).astype(np.uint8)  # the subject, just above the horizon
    return a


def test_darker_subject_for_a_better_number_is_a_regression(tmp_path):
    s = ready(tmp_path)
    write(tmp_path, s, picture(), n=1)
    write(tmp_path, s, darker(picture(flat_from=0.97)), n=2)  # less even surface, dark subject
    f = tmp_path / "round2.trace.json"
    r = gate.round_report({"png": str(tmp_path / "round2.png"), "trace": json.loads(f.read_text()), "spec": s})
    assert "regression" in bad(r["rules"])
    got = json.loads(f.read_text())["gate"]["regression"]
    assert got["against"] == "round1.png" and got["drop"] > 0.3 and "uniform_area" in got["improved"]


GOLDEN = Path("P:/Arsitektur/SEMESTER 5/SPA 5/_render-3body/golden")  # owner's rounds; absent on other machines


@pytest.mark.skipif(not (GOLDEN / "round30.png").is_file(), reason="no golden rounds here")
def test_golden_rounds(tmp_path):
    u = {n: gate.uniform_area(gate.load(GOLDEN / f"round{n}.png")) for n in (26, 30)}
    assert abs(u[26] - u[30]) <= 0.02 and min(u.values()) > gate.UNIFORM_MAX
    for n in (24, 25):
        for ext in ("png", "trace.json"):
            (tmp_path / f"round{n}.{ext}").write_bytes((GOLDEN / f"round{n}.{ext}").read_bytes())
    t = json.loads((tmp_path / "round25.trace.json").read_text(encoding="utf-8"))
    r = gate.round_report({"png": str(tmp_path / "round25.png"), "trace": t, "spec": t["spec"]})
    assert "regression" in bad(r["rules"])


def test_render_wait_refuses_a_failing_final(tmp_path):
    f = tmp_path / "spec.json"
    f.write_text(json.dumps(spec(tmp_path, lens=40)), encoding="utf-8")
    sent = []
    r = be.render_wait(str(f), sent.append, "code")
    assert r["ok"] is False and r["error"] == "final gate" and "card" in bad(r["gate"]["rules"]) and not sent


def test_preview_round_reports_failed_rules_and_final_is_graded(tmp_path):
    s = ready(tmp_path)
    for quality, name in (("preview", "round1"), ("final", "final-a")):
        if quality == "final":
            write(tmp_path, s, picture(), n=2)
        f = tmp_path / "spec.json"
        f.write_text(json.dumps({**s, "quality": quality}), encoding="utf-8")
        png = tmp_path / f"{name}.png"

        def send(code, png=png):
            Image.fromarray(picture(flat_from=0.6)).save(png)
            t = {**trace(s), "image": str(png), "device": "GPU", "check_ok": True}
            png.with_name(png.stem + ".trace.json").write_text(json.dumps(t), encoding="utf-8")
            return {"ok": True, "result": {"images": [str(png)]}}
        r = be.render_wait(str(f), send, "code")
        if quality == "preview":
            assert "uniform_area" in {x["rule"] for x in r["views"][0]["gate_failed"]}
        else:
            assert Path(r["graded"][0]).is_file()


def test_card_is_the_same_after_normalize(tmp_path):
    s = spec(tmp_path, lens=35)
    cam = s["views"][0]["camera"]
    del cam["lens_mm"]
    cam["lens"] = "natural-35"
    n = rs.normalize({**s, "version": 1, "engine": "blender", "model": "m.glb"}, rs.load_data())
    assert gate.card(n)["id"] == gate.card(s)["id"]


def test_grade_lifts_blacks_keeps_range_and_original(tmp_path):
    a = np.linspace(0, 1, 256, dtype=np.float32)[None, :, None].repeat(64, 0).repeat(3, 2)
    g = grade.apply(a)
    assert g.min() > 0.01 and g.max() < 0.995
    m = g.mean(0)
    assert m[-30, 0] > m[-30, 2] and m[30, 2] > m[30, 0]  # warm highlights, cool shadows
    assert np.array_equal(g, grade.apply(a))
    p = tmp_path / "final-a.png"
    Image.fromarray((a * 255).astype(np.uint8)).save(p)
    before = p.read_bytes()
    assert Path(grade.file(p)).name == "final-a-graded.png" and p.read_bytes() == before


def _backend(monkeypatch):
    """backend_blender with stand-in Blender modules: the gate must stop `run` before it touches a scene."""
    import importlib
    from unittest.mock import MagicMock
    for name in ("bpy", "bpy_extras", "bpy_extras.object_utils", "mathutils", "mathutils.bvhtree"):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    monkeypatch.delitem(sys.modules, "backend_blender", raising=False)
    bb = importlib.import_module("backend_blender")
    monkeypatch.setitem(sys.modules, "backend_blender", bb)
    monkeypatch.setattr(bb, "_new_scene", lambda: (_ for _ in ()).throw(AssertionError("scene built")))
    return bb


def test_backend_refuses_a_final_without_an_approved_card(tmp_path, monkeypatch):
    s = {**ready(tmp_path), "version": 1, "engine": "blender", "model": str(tmp_path / "m.glb"), "purpose": "presentation"}
    s["output"].update(width=800, height=1200)
    del s["approved_card"]
    write(tmp_path, s, picture())
    (tmp_path / "m.glb").write_bytes(b"x")
    (tmp_path / "s.json").write_text(json.dumps(s), encoding="utf-8")
    with pytest.raises(ValueError, match="final gate") as e:
        _backend(monkeypatch).run(str(tmp_path / "s.json"))
    assert "card" in str(e.value) and "preview" in str(e.value)  # a report per rule


def test_render_code_reloads_every_script_the_backend_imports():
    import re
    import blender_client as bc
    src = (Path(be.__file__).parent / "backend_blender.py").read_text(encoding="utf-8")
    local = {m for m in re.findall(r"^import (\w+)", src, re.M) if (Path(be.__file__).parent / f"{m}.py").is_file()}
    code = bc.render_code("s.json")
    loaded = set(re.findall(r"\w+", code.split("for m in (")[1].split("): importlib")[0]))
    assert local | {"gate", "grade"} <= loaded
