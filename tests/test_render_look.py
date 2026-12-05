"""S1b 3body-render: look.analyze and look.compare on synthetic images (numpy + PIL only)."""
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import look  # noqa: E402

W, H, SKY = 600, 400, 160  # sky is the top 160 rows: horizon at 0.6 of the height from the bottom


def warm_low_sun():
    """Orange sky gradient, warm ground, long hard-edged shadows to the right of three blocks."""
    img = np.zeros((H, W, 3), np.float32)
    t = np.linspace(0, 1, SKY)[:, None]
    img[:SKY] = (np.array([250, 150, 80]) * (1 - t) + np.array([255, 205, 150]) * t)[:, None, :]
    img[SKY:] = [205, 150, 100]
    for x0 in (60, 250, 430):
        img[230:330, x0:x0 + 40] = [170, 110, 70]  # block, lit face
        img[300:330, x0 + 40:x0 + 160] = [55, 40, 38]  # long cast shadow, sharp edge
    return img.astype(np.uint8)


def cool_overcast():
    """Flat grey-blue sky, cool ground, one soft dark blob without edges."""
    img = np.zeros((H, W, 3), np.float32)
    img[:SKY] = [200, 206, 218]
    img[SKY:] = [128, 134, 146]
    yy, xx = np.mgrid[0:H, 0:W]
    blob = np.exp(-(((xx - 300) / 140.0) ** 2 + ((yy - 300) / 60.0) ** 2))
    img[SKY:] *= (1 - 0.35 * blob[SKY:])[..., None]
    return img.astype(np.uint8)


@pytest.fixture
def files(tmp_path):
    out = {}
    for name, f in (("warm", warm_low_sun), ("cool", cool_overcast)):
        out[name] = tmp_path / f"{name}.png"
        Image.fromarray(f()).save(out[name])
    return out


def test_analyze_fields_and_ranges(files):
    a = look.analyze(files["warm"])
    for k in ("luma_median", "luma_p05", "luma_p95", "contrast", "clip_black", "clip_white", "warmth", "kelvin",
              "saturation", "sky_share", "horizon", "shadow_share", "shadow_hardness", "sun_side", "sun_elevation",
              "subject_fill", "subject_centroid", "size"):
        assert k in a, k
    assert 0 <= a["luma_p05"] <= a["luma_median"] <= a["luma_p95"] <= 1
    assert max(a["size"]) <= look.MAX_SIDE


def test_warm_low_sun_against_cool_overcast(files):
    w, c = look.analyze(files["warm"]), look.analyze(files["cool"])
    assert w["warmth"] > 0 > c["warmth"]
    assert w["kelvin"] < c["kelvin"]
    assert w["saturation"] > c["saturation"]
    assert w["shadow_hardness"] > c["shadow_hardness"] + 0.2
    assert c["sun_elevation"] == "none" and w["sun_elevation"] in ("low", "mid")
    assert w["sun_side"] == "left"  # shadows fall to the right
    for a in (w, c):
        assert abs(a["sky_share"] - SKY / H) < 0.08
        assert abs(a["horizon"] - (1 - SKY / H)) < 0.08


def test_compare_gives_signed_spec_changes(files):
    d = look.compare(files["cool"], files["warm"])  # render is cool overcast, target is the warm reference
    assert d["deltas"]["warmth"] > 0 and d["deltas"]["kelvin"] < 0
    fields = {c["field"]: c for c in d["changes"]}
    assert fields["look.kelvin"]["delta"] < 0
    assert fields["mood"]["value"] == "golden-hour"
    back = look.compare(files["warm"], files["cool"])
    assert {c["field"]: c for c in back["changes"]}["mood"]["value"] == "overcast"
    assert len(d["changes"]) <= 5


def test_compare_exposure_sign():
    dark = np.full((300, 400, 3), 40, np.uint8)
    bright = np.full((300, 400, 3), 140, np.uint8)
    ch = {c["field"]: c for c in look.compare(dark, bright)["changes"]}
    assert ch["look.exposure_ev"]["delta"] > 1.0
    assert look.compare(dark, dark)["changes"] == []


def test_one_run_under_one_second(tmp_path):
    p = tmp_path / "big.png"
    Image.fromarray(np.random.default_rng(1).integers(0, 255, (1000, 1600, 3), dtype=np.uint8)).save(p)
    look.analyze(p)  # warm import caches
    t = time.perf_counter()
    look.analyze(p)
    assert time.perf_counter() - t < 1.0
