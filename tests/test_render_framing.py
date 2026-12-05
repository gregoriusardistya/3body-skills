"""S2 3body-render: automatic shots, light and the preview ladder (framing.py)."""
import json
import math
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "3body-render"
sys.path.insert(0, str(SKILL / "scripts"))
import framing as fm  # noqa: E402
import project as pj  # noqa: E402
import render_spec as rs  # noqa: E402

SITE = [0, 0, 0, 150, 70, 12]
TERRAIN = [-165, -205, -10, 315, 275, 30]  # 480 m context layer around the site


@pytest.fixture(autouse=True)
def no_user_overlay(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))


@pytest.fixture
def data():
    return rs.load_data()


@pytest.fixture
def ctx(tmp_path):
    src = tmp_path / "site.3dm"
    src.write_bytes(b"v1")
    glb = tmp_path / "_render-3body" / "site.glb"
    glb.parent.mkdir()
    glb.write_bytes(b"glb")
    objs = [("Site::Massa", (x, y, 0, x + 30, y + 14, 12)) for x in range(0, 150, 30) for y in range(0, 70, 14)]
    objs.append(("Neighborhood::Kontur", tuple(TERRAIN)))
    pj.write_probe(glb, pj.build_probe(objs, "Meters", "Z", 0.0, {"lat": -6.9, "lon": 107.6}, str(src), pj.sha256(src)))
    return pj.resolve(glb, {"project": {"context": ["Neighborhood::*"]}})


def _by(views):
    return {v["name"]: v for v in views}


def test_hero_and_aerial_frame_the_site_not_the_terrain(ctx, data):
    assert ctx["subject_box"] == SITE
    fr = data["framing"]["presentation"]
    views = _by(fm.shots(ctx, "presentation", {}, data))
    assert set(views) == {"hero", "aerial"}
    for v in views.values():
        assert fr["fill"][0] <= v["fill"] <= fr["fill"][1] and v["fill_ok"], v["name"]
        assert fm.fill(v, TERRAIN) > 1  # the terrain is larger than the frame: the site is the subject
        assert v["target"][:2] == [75, 35]
        assert v["lens_fallback"] is None
    hero, aerial = views["hero"], views["aerial"]
    assert hero["lens_mm"] == 35 and hero["eye"][2] == pytest.approx(1.6)
    assert hero["vertical_correction"] and hero["eye_height_m"] == 1.6
    assert hero["shift"] == pytest.approx(((6 - 1.6) / math.dist(hero["eye"][:2], [75, 35])) / (18 / 35 / 1.5), rel=1e-3)
    assert TERRAIN[0] < hero["eye"][0] < TERRAIN[3] and TERRAIN[1] < hero["eye"][1] < TERRAIN[4]
    assert not aerial["vertical_correction"] and aerial["shift"] == 0
    pitch = math.degrees(math.atan2(aerial["eye"][2] - 6, math.dist(aerial["eye"][:2], [75, 35])))
    assert pitch == pytest.approx(fr["aerial_deg"], abs=0.01)


def test_24mm_only_when_the_35mm_eye_leaves_the_site(ctx, data):
    small = dict(ctx, context_box=[-40, -40, -1, 190, 110, 5])  # site edge close to the subject
    hero = _by(fm.shots(small, "presentation", {}, data))["hero"]
    assert hero["lens_mm"] == 24 and "leaves the site" in hero["lens_fallback"]
    assert -40 <= hero["eye"][0] <= 190 and -40 <= hero["eye"][1] <= 110


def test_blocked_view_turns_in_15_degree_steps(ctx, data):
    calls = []

    def clear(eye, target):
        calls.append(eye)
        return 0.9 if len(calls) <= 3 else 0.0  # straight, +15 and -15 are blocked

    hero = _by(fm.shots(ctx, "presentation", {"views": ["hero"]}, data, clear))["hero"]
    assert hero["turn_deg"] == 30
    assert [t["turn_deg"] for t in hero["turns"]] == [0, 15, -15, 30]
    assert [t["blocked"] for t in hero["turns"]] == [0.9, 0.9, 0.9, 0.0]
    assert fm.fill(hero, SITE) == pytest.approx(hero["fill"])


def test_always_blocked_keeps_the_best_turn_and_warns(ctx, data):
    hero = fm.shots(ctx, "presentation", {"views": ["hero"]}, data, lambda e, t: 0.8)[0]
    assert len(hero["turns"]) == 9 and max(abs(t["turn_deg"]) for t in hero["turns"]) == 60
    assert "blocked_view" in hero["warnings"]


def test_fallback_raised_eye_wins_when_every_turn_is_blocked(ctx, data):
    fb = data["framing"]["presentation"]["fallback"]
    hero = fm.shots(ctx, "presentation", {"views": ["hero"]}, data, lambda e, t: 0.9 if e[2] < 3 else 0.0)[0]
    assert len(hero["turns"]) == 9 and hero["hero_fallback"] == "raised_eye"
    assert hero["eye_height_m"] == fb["raise_eye_m"][0] and hero["eye"][2] == pytest.approx(fb["raise_eye_m"][0])
    assert hero["fallback"] == [{"step": "raised_eye", "eye_height_m": fb["raise_eye_m"][0], "blocked": 0.0}]
    assert hero["blocked"] == 0.0 and "blocked_view" not in hero["warnings"] and hero["vertical_correction"]


def test_fallback_steps_closer_when_every_height_is_blocked(ctx, data):
    fr = data["framing"]["presentation"]
    first = []

    def clear(e, t):  # the 9 turns and every raised eye are blocked
        first.append(math.dist(e[:2], t[:2]))
        return 0.9 if len(first) <= 9 + len(fr["fallback"]["raise_eye_m"]) else 0.0

    hero = fm.shots(ctx, "presentation", {"views": ["hero"]}, data, clear)[0]
    steps = [s["step"] for s in hero["fallback"]]
    assert steps == ["raised_eye"] * len(fr["fallback"]["raise_eye_m"]) + ["closer"]
    assert hero["hero_fallback"] == "closer" and hero["lens_mm"] == fr["lens_fallback_mm"]
    assert hero["eye_height_m"] == fr["eye_height_m"] and math.dist(hero["eye"][:2], [75, 35]) < first[0]
    d24 = fm._fit("hero", SITE, hero["fallback"][-1]["azimuth_deg"], fr["lens_fallback_mm"], fr, 0.0,
                  1 - sum(fr["margin"]))
    assert hero["fallback"][-1]["distance_m"] >= d24 - 0.01  # never closer than the 24 mm fit


def test_fallback_gives_the_aerial_when_everything_is_blocked(ctx, data):
    fr = data["framing"]["presentation"]
    hero = fm.shots(ctx, "presentation", {"views": ["hero"]}, data, lambda e, t: 0.9)[0]
    n = len(fr["fallback"]["raise_eye_m"]) + fr["fallback"]["closer_steps"] + 1
    assert hero["name"] == "hero" and hero["hero_fallback"] == "aerial" and len(hero["fallback"]) == n
    assert not hero["vertical_correction"] and "eye_height_m" not in hero
    assert {"hero_is_aerial", "blocked_view"} <= set(hero["warnings"])
    assert "eye_height_m" not in fm.spec_view(hero)["camera"]


def test_clear_hero_has_no_fallback(ctx, data):
    hero = fm.shots(ctx, "presentation", {"views": ["hero"]}, data, lambda e, t: 0.0)[0]
    assert hero["hero_fallback"] is None and hero["fallback"] == [] and hero["blocked"] == 0.0


def test_fallback_data_is_ordered(data):
    for name, fr in data["framing"].items():
        if name.startswith("_"):
            continue
        h = fr["fallback"]["raise_eye_m"]
        assert h == sorted(h) and h[0] > fr["eye_height_m"], name
        assert fr["fallback"]["closer_steps"] >= 1, name


def test_presentation_sun_is_low_and_45_degrees_to_the_main_facade(ctx, data):
    light = fm.shots(ctx, "presentation", {}, data)[0]["light"]
    assert light["kind"] == "sun" and 15 <= light["elevation_deg"] <= 25
    assert light["facade_azimuth_deg"] == 0  # long side faces +Y; south of the equator the sun is north
    gap = (light["azimuth_deg"] - light["facade_azimuth_deg"] + 180) % 360 - 180
    assert abs(gap) == pytest.approx(data["framing"]["presentation"]["sun_to_facade_deg"])


def test_north_deg_turns_the_azimuths(ctx, data):
    turned = fm.shots(dict(ctx, north_deg=90), "presentation", {}, data)[0]["light"]
    assert turned["facade_azimuth_deg"] == 90  # model +Y now points east


def test_no_north_uses_model_y_and_warns(ctx, data):
    views = fm.shots(dict(ctx, north_deg=None), "presentation", {}, data)
    assert all("north_warning" in v["warnings"] for v in views)
    assert views[0]["light"]["facade_azimuth_deg"] == 0


def test_design_check_is_overcast(ctx, data):
    light = fm.shots(ctx, "design-check", {}, data)[0]["light"]
    assert light == {"kind": "overcast", "mood": "overcast"}


def test_no_subject_box_is_refused(data):
    with pytest.raises(ValueError):
        fm.shots({"subject_box": None}, "presentation", {}, data)


def test_ladder_preview_and_final(data):
    fr = data["framing"]["presentation"]["preview"]
    pre, fin = fm.ladder("presentation", data, "preview"), fm.ladder("presentation", data, "final")
    assert pre == {"width": fr["width"], "height": round(fr["width"] / fm.ASPECT), "samples": fr["samples"],
                   "denoise": True, "adaptive": False}
    assert fin["width"] == fr["width"] * fm.FINAL_SCALE and fin["adaptive"] and "samples" not in fin


def test_spec_view_passes_check(ctx, data, tmp_path):
    views = [fm.spec_view(v) for v in fm.shots(ctx, "presentation", {}, data)]
    (tmp_path / "site.glb").write_bytes(b"glb")
    spec = {"version": 1, "engine": "blender", "model": str(tmp_path / "site.glb"), "mood": "clear-noon",
            "output": {"dir": str(tmp_path), "width": 480, "height": 320}, "views": views}
    assert rs.check(spec) == [], json.dumps(views)


def test_closer_is_skipped_when_the_hero_is_at_the_24mm_fit(ctx, data):
    small = dict(ctx, context_box=[-40, -40, -1, 190, 110, 5])  # 24 mm eye held at the site edge
    hero = fm.shots(small, "presentation", {"views": ["hero"]}, data, lambda e, t: 0.9)[0]
    closer = [s for s in hero["fallback"] if s["step"] == "closer"]
    assert len(closer) == 1 and "skipped" in closer[0]
