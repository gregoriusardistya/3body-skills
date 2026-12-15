"""Site backdrop plate: spec key, rotation, sky cut and golden grade (pure parts, no Blender)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import plate  # noqa: E402
import render_spec as rs  # noqa: E402


def _pano():
    """200x100 equirect: blue sky, a dark green hill in columns 50..80 up to row 42, ground from row 50."""
    a = np.zeros((100, 200, 3), np.float32)
    a[:] = (0.43, 0.59, 0.77)
    a[50:] = (0.30, 0.38, 0.20)
    a[42:50, 50:80] = (0.25, 0.32, 0.22)
    return a


def test_sky_is_cut_and_the_hill_and_ground_stay():
    alpha = plate.rgba(_pano())[..., 3]
    assert alpha[10, 100] == 0 and alpha[38, 65] == 0 and alpha[43, 150] == 0
    assert alpha[45, 65] == 1 and alpha[80, 10] == 1


def test_grade_is_warmer_and_hazier_near_the_horizon():
    out = plate.rgba(_pano())
    near, far = out[95, 10, :3], out[51, 10, :3]
    assert near[0] / near[2] > 0.30 / 0.20
    assert far.mean() > near.mean()


def test_rotation_is_the_compass_bearing_of_the_image_centre():
    assert plate.turn_deg({"rotation_deg": 90}, north_deg=0) == 0
    assert plate.turn_deg({"rotation_deg": 120}, north_deg=30) == 0
    assert plate.turn_deg({"rotation_deg": 80}, north_deg=0) == 350


def test_spec_accepts_plate_and_names_faults(tmp_path):
    img = tmp_path / "p.jpg"
    img.write_bytes(b"x")
    assert rs.check_site({"north_deg": 0, "plate": {"path": str(img), "rotation_deg": 10}}) == []
    assert rs.check_site({"plate": {"path": str(img), "warm": [1.0, 1.0, 1.0], "haze": [0.75, 0.80, 0.85], "haze_max": 0.4, "haze_deg": 12}}) == []
    assert rs.check_site({"plate": {"path": str(tmp_path / "no.jpg")}})
    assert rs.check_site({"plate": {"path": str(img), "spin": 1}})
    assert rs.check_site({"plate": {"path": str(img), "warm": [1.0, 1.0]}})
    assert rs.check_site({"plate": {"path": str(img), "haze_max": 1.5}})


def test_cool_climate_override_avoids_warm_tint():
    default = plate.rgba(_pano())
    cool = plate.rgba(_pano(), warm=(1.0, 1.0, 1.0), haze_color=(0.75, 0.80, 0.85), haze_max=0.35, haze_deg=10.0)
    near, far = cool[95, 10, :3], cool[51, 10, :3]
    assert near[1] > near[0] and near[1] > near[2]
    assert abs((near[0] / near[2]) - (0.30 / 0.20)) < 1e-3
    assert (near[0] / near[2]) < (default[95, 10, 0] / default[95, 10, 2])
    assert (far[2] / far[0]) > (default[51, 10, 2] / default[51, 10, 0])
