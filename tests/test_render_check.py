"""R5 3body-render: render_check rejects black, white and clipped frames and a drifting trace."""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import render_check as rcheck  # noqa: E402


def _save(tmp_path, colour, name="v"):
    png = tmp_path / f"{name}.png"
    Image.new("RGB", (40, 40), colour).save(png)
    (tmp_path / f"{name}.trace.json").write_text(json.dumps({"vertical_drift_px": 0.1}))
    return png


def test_mid_grey_frame_passes(tmp_path):
    r = rcheck.check(_save(tmp_path, (110, 120, 100)))
    assert r["ok"] and 0.2 < r["mean_luminance"] < 0.6


@pytest.mark.parametrize("colour,word", [((0, 0, 0), "dark"), ((255, 255, 255), "bright")])
def test_black_or_white_frame_fails(tmp_path, colour, word):
    r = rcheck.check(_save(tmp_path, colour))
    assert not r["ok"] and any(word in f for f in r["faults"])


def test_clipped_share_is_counted(tmp_path):
    png = tmp_path / "v.png"
    im = Image.new("RGB", (10, 10), (120, 120, 120))
    im.paste((0, 0, 0), (0, 0, 10, 4))  # 40 % pure black
    im.save(png)
    assert rcheck.check(png, trace={"vertical_drift_px": 0})["black_clip"] == pytest.approx(0.4)


def test_drift_over_half_a_pixel_fails(tmp_path):
    png = _save(tmp_path, (110, 120, 100))
    r = rcheck.check(png, trace={"vertical_drift_px": 0.8})
    assert not r["ok"] and any("drift" in f for f in r["faults"])


def test_missing_image_or_trace_fails(tmp_path):
    assert not rcheck.check(tmp_path / "none.png")["ok"]
    Image.new("RGB", (4, 4), (100, 100, 100)).save(tmp_path / "a.png")
    assert not rcheck.check(tmp_path / "a.png")["ok"]  # no trace beside it


def test_cli_exit_code(tmp_path):
    assert rcheck.main([str(_save(tmp_path, (110, 120, 100)))]) == 0
    assert rcheck.main([str(_save(tmp_path, (0, 0, 0), "b"))]) == 1


def test_cli_writes_flat_scores_into_the_trace(tmp_path):
    png = _save(tmp_path, (110, 120, 100))
    assert rcheck.main([str(png)]) == 0
    t = json.loads((tmp_path / "v.trace.json").read_text())
    assert t["check_ok"] is True and 0.2 < t["mean_luminance"] < 0.6 and "black_clip" in t and t["vertical_drift_px"] == 0.1


def test_histogram_check_matches_the_image_check(tmp_path):
    png = _save(tmp_path, (110, 120, 100))
    hist = Image.open(png).convert("L").histogram()
    assert rcheck.check_hist(hist, {"vertical_drift_px": 0.1}) == rcheck.check(png)


@pytest.mark.parametrize("fill,ok", [(0.45, True), (0.12, False), (0.9, False)])
def test_subject_fill_must_lie_in_the_band(tmp_path, fill, ok):
    png = _save(tmp_path, (110, 120, 100))
    r = rcheck.check(png, trace={"vertical_drift_px": 0.0, "fill": fill, "fill_band": [0.25, 0.70]})
    assert r["ok"] is ok and r["fill"] == fill
    assert ok or any("fill" in f for f in r["faults"])


def test_no_fill_in_the_trace_is_not_a_fault(tmp_path):
    assert rcheck.check(_save(tmp_path, (110, 120, 100)))["ok"]


def test_a_small_magenta_patch_is_a_broken_image(tmp_path):
    png = _save(tmp_path, (110, 120, 100))
    im = Image.open(png).resize((200, 200))
    im.paste((255, 0, 255), (0, 0, 10, 10))  # 0.25 %
    im.save(png)
    r = rcheck.check(png)
    assert not r["ok"] and any("magenta" in f for f in r["broken"])
    assert rcheck.main([str(png)]) == 1
    assert json.loads(png.with_suffix(".trace.json").read_text())["check"]["broken"] == r["broken"]


def test_nan_and_all_black_are_broken(tmp_path):
    import numpy as np
    px = np.full((100, 3), 0.5)
    px[0] = np.nan
    assert any("NaN" in f for f in rcheck.magenta(px))
    assert any("black" in f for f in rcheck.check(_save(tmp_path, (0, 0, 0)))["broken"])


@pytest.mark.parametrize("extra,word", [
    ({"plants_on": {"Sirkulasi::Jalan Kendaraan": 4, "Lanskap::Tanah": 900}}, "Jalan"),
    ({"sizes": {"tree": {"a": 8.0, "b": 9.0, "c": 10.0, "bk_wall": 40.0}}}, "bk_wall")])
def test_scene_faults_from_the_trace(tmp_path, extra, word):
    trace = {"vertical_drift_px": 0.1, **extra}
    r = rcheck.check(_save(tmp_path, (110, 120, 100)), trace=trace)
    assert not r["ok"] and len(r["broken"]) == 1 and word in r["broken"][0]
    assert trace["check"]["broken"] == r["broken"]


def test_plants_on_soil_and_even_sizes_are_not_broken(tmp_path):
    trace = {"vertical_drift_px": 0.1, "plants_on": {"Lanskap::Tanah": 900}, "sizes": {"tree": {"a": 8, "b": 9, "c": 20}}}
    r = rcheck.check(_save(tmp_path, (110, 120, 100)), trace=trace)
    assert r["ok"] and r["broken"] == []
