"""3body-photomontage composite.py: layered composite from render passes, with checks that can fail."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-photomontage" / "scripts"))
import composite as cp  # noqa: E402

W, H = 360, 240  # lens 36 mm: focal length 360 px; level camera: horizon at row 120


def save(path, a):
    a = np.asarray(a)
    Image.fromarray(a if a.dtype == np.uint16 else (a * 255 + 0.5).astype(np.uint8)).save(path)
    return str(path)


def job(tmp_path, eye_z=1.65, plate=True, mist=0.5, people=True):
    """Render: sky above the horizon (alpha 0), grey ground below. Camera looks along +Y."""
    alpha = np.zeros((H, W))
    alpha[H // 2:] = 1
    mm = np.where(alpha > 0, 30000, 65535).astype(np.uint16)  # 16-bit PNG depth is millimetres
    passes = {"beauty": save(tmp_path / "round1.beauty.png", np.full((H, W, 3), 0.4)),
              "alpha": save(tmp_path / "round1.alpha.png", (alpha * 65535).astype(np.uint16)),
              "depth": save(tmp_path / "round1.depth.png", mm),
              "mist": save(tmp_path / "round1.mist.png", np.full((H, W), mist))}
    person = {"asset": "walker.png", "kind": "cutout", "height_m": 1.75, "activity": "walking", "license": "CC0"}
    spec = {"output": {"passes": list(passes)}, "people": [{**person, "at": [0, 10]}] if people else []}
    if plate:
        pano = np.zeros((90, 180, 3))
        pano[:, :] = (0.5, 0.7, 1.0)  # bright blue photo sky: must be cut away
        pano[40:] = (0.1, 0.4, 0.1)  # photo land from 10 degrees down
        spec["site"] = {"plate": {"path": save(tmp_path / "plate.png", pano), "rotation_deg": 0}}
    trace = {"view": "hero", "frame": {"eye": [0, 0, eye_z], "target": [0, 10, eye_z], "lens_mm": 36, "shift_y": 0},
             "passes": passes, "eye_above_ground_m": eye_z,
             "people": [{**person, "height": 1.75, "at": [0, 10, 0]}] if people else [],
             "assets_used": [{"id": "tree_a", "license": "CC0", "sha256": "x"}]}
    (tmp_path / "round1.trace.json").write_text(json.dumps(trace))
    (tmp_path / "spec.json").write_text(json.dumps(spec))
    return tmp_path / "spec.json", tmp_path / "round1.trace.json"


def test_writes_final_layers_manifest_and_licences(tmp_path):
    res = cp.run(*job(tmp_path))
    out = Path(res["dir"])
    final = np.asarray(Image.open(res["final"]).convert("RGB"), float) / 255
    assert final[110, 20, 1] > final[110, 20, 2] + 0.1  # photo land just above the horizon, behind alpha 0
    assert abs(final[20, 20, 1] - final[20, 20, 2]) < 0.08  # render sky stays: the photo sky is cut
    manifest = json.loads((out / "manifest.json").read_text())
    names = [x["file"] for x in manifest["layers"]]
    assert all((out / n).is_file() for n in names)
    assert [x["role"] for x in manifest["layers"]] == ["sky", "plate", "render", "haze"]
    licences = json.loads((out / "licenses.json").read_text())
    assert {x["license"] for x in licences["assets"]} == {"CC0"} and len(licences["assets"]) == 2
    assert licences["unrecorded"] == ["site plate"]


def test_mist_pulls_the_render_toward_the_haze(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    near = cp.run(*job(tmp_path / "a", people=False, mist=0.0))
    far = cp.run(*job(tmp_path / "b", people=False, mist=1.0))
    px = lambda r: np.asarray(Image.open(r["final"]).convert("L"), float)[200, 50]  # noqa: E731
    assert px(far) > px(near) + 15


@pytest.mark.parametrize("change, words", [
    (lambda p, t: Path(t["passes"]["mist"]).unlink(), "mist"),
    (lambda p, t: save(t["passes"]["alpha"], np.ones((10, 10))), "size"),
    (lambda p, t: t["passes"].pop("depth"), "depth"),
    (lambda p, t: p["people"][0].pop("license"), "license"),
    (lambda p, t: t["people"][0].update(height=2.3, at=[0, 10, 0]), "horizon"),
    (lambda p, t: t["people"][0].update(at=[0, 10, 1.5]), "horizon"),
    (lambda p, t: t["people"][0].pop("at"), "feet"),
    (lambda p, t: t.pop("people"), "no people"),
])
def test_check_fails(tmp_path, change, words):
    spec_path, trace_path = job(tmp_path)
    spec, trace = json.loads(spec_path.read_text()), json.loads(trace_path.read_text())
    change(spec, trace)
    spec_path.write_text(json.dumps(spec))
    trace_path.write_text(json.dumps(trace))
    with pytest.raises(cp.Fault, match=words):
        cp.run(spec_path, trace_path)


def test_a_raised_camera_allows_heads_below_the_horizon(tmp_path):
    assert cp.run(*job(tmp_path, eye_z=3.4))["ok"]


def test_fourth_round_is_refused_without_a_reason(tmp_path):
    files = job(tmp_path)
    for _ in range(3):
        cp.run(*files)
    with pytest.raises(cp.Fault, match="3 composite rounds"):
        cp.run(*files)
    assert cp.run(*files, override="owner asked")["round"] == 4


def test_plate_follows_the_compass(tmp_path):
    pano = np.zeros((90, 180, 3))
    pano[:, 90:135, 0] = 1  # red from bearing 0 to 90 when rotation_deg is 0
    frame = {"eye": [0, 0, 0], "target": [0, 10, 0], "lens_mm": 36, "shift_y": 0}
    cam = cp.Camera(frame, W, H)
    img = cp.plate_view(pano, cam, rotation_deg=0, north_deg=0)
    assert img[60, W - 20, 0] > 0.9 and img[60, 20, 0] < 0.1
    turned = cp.plate_view(pano, cam, rotation_deg=0, north_deg=90)  # true north 90 deg counter-clockwise
    assert turned[60, 20, 0] > 0.9 and turned[60, W - 20, 0] < 0.1  # the view looks east now


def test_reads_the_float_exr_depth_of_the_engine(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENCV_IO_ENABLE_OPENEXR", "1")
    import cv2
    cv2.imwrite(str(tmp_path / "d.exr"), np.full((4, 6), 12.5, np.float32))
    assert cp.read(tmp_path / "d.exr", "depth")[0, 0] == 12.5
