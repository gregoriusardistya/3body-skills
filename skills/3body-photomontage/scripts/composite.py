"""Hero photomontage composite from the passes of one 3body-render image: the land of the site photo behind the
alpha, haze by depth, final grade, editable layers and licences. People are already in the render (spec.people);
this script checks their licence and head height from the trace.

    usage: py -3 composite.py <spec.json> <round.trace.json> [--haze 0..1] [--override "<reason>"]

Writes <tag>-hero.png and <tag>-layers/ (one PNG for each layer, manifest.json, licenses.json)."""
import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RENDER = Path(__file__).resolve().parents[2] / "3body-render" / "scripts"
sys.path.append(str(RENDER))
import grade  # noqa: E402
import plate as site_plate  # noqa: E402
import render_core as rc  # noqa: E402

HAZE_RGB = np.array((0.78, 0.81, 0.80), np.float32)  # overcast, slightly green-grey
HAZE_MAX, HAZE_DEPTH_M = 0.45, (25.0, 250.0)
EYE_OF_HEIGHT, EYE_M, HORIZON_TOL_M, ADULT_MIN_M = 0.935, 1.65, 0.30, 1.45
MAX_ROUNDS = 3
NOT_STANDING = ("sit", "lie", "lying", "kneel", "crouch", "child")


class Fault(Exception):
    pass


class Camera:
    """The level shift-lens camera of the trace. shift_y is in half frame heights."""

    def __init__(self, frame, w, h):
        eye, tgt = np.array(frame["eye"], float), np.array(frame["target"], float)
        if abs(tgt[2] - eye[2]) > 1e-3:
            raise Fault("camera is not level: set vertical_correction for a photomontage")
        self.eye, self.w, self.h = eye, w, h
        fwd = (tgt - eye)[:2]
        self.fwd = fwd / np.linalg.norm(fwd)
        self.right = np.array((self.fwd[1], -self.fwd[0]))
        self.f = max(w, h) / 2 * frame["lens_mm"] / rc.SENSOR_HALF_W_MM
        self.horizon = h * (0.5 + frame.get("shift_y", 0) / 2)

def plate_view(pano, cam, rotation_deg, north_deg):
    """The part of a 360 degree equirectangular photo that the camera sees. rotation_deg: compass bearing of the
    centre column. north_deg: model +Y to true north, counter-clockwise (render spec site.north_deg)."""
    x = (np.arange(cam.w) + 0.5 - cam.w / 2) / cam.f
    up = (cam.horizon - (np.arange(cam.h) + 0.5)) / cam.f
    dx = cam.fwd[0] + x * cam.right[0]
    dy = cam.fwd[1] + x * cam.right[1]
    bearing = np.degrees(np.arctan2(dx, dy)) + north_deg
    elevation = np.degrees(np.arctan2(up[:, None], np.hypot(dx, dy)[None, :]))
    ph, pw = pano.shape[:2]
    col = (((bearing - rotation_deg) / 360 + 0.5) % 1 * pw).astype(int) % pw
    row = np.clip(((90 - elevation) / 180 * ph).astype(int), 0, ph - 1)
    return pano[row, col[None, :]]  # keeps an alpha channel


def read(path, name):
    """Float array of one pass. 16-bit PNG depth is in millimetres; EXR depth is in metres."""
    if not path.is_file():
        raise Fault(f"pass {name}: file is missing: {path}")
    if path.suffix.lower() == ".exr":
        os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
        import cv2
        a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if a is None:
            raise Fault(f"pass {name}: cannot read EXR {path}")
        return np.asarray(a[..., 2] if a.ndim == 3 else a, np.float32)  # OpenCV order is BGR: 2 is the R channel
    im = Image.open(path)
    if im.mode.startswith("I"):
        return np.asarray(im, np.float32) / (1000 if name == "depth" else 65535)
    if name == "beauty":
        return np.asarray(im.convert("RGB"), np.float32) / 255
    if name == "alpha" and "A" in im.getbands():
        return np.asarray(im.getchannel("A"), np.float32) / 255
    if name == "depth":
        raise Fault("pass depth: an 8-bit image has no metres; use EXR or 16-bit PNG")
    return np.asarray(im.convert("L"), np.float32) / 255


def load_passes(spec, trace, base):
    listed = trace.get("passes") or {}
    if isinstance(listed, list):  # file names <tag>.<pass>.<ext>
        listed = {Path(p).stem.rsplit(".", 1)[-1]: p for p in listed}
    need = {"beauty", "alpha", *((spec.get("output") or {}).get("passes") or [])}
    if not need & {"mist", "depth"}:
        need.add("mist")
    missing = sorted(need - set(listed))
    if missing:
        raise Fault(f"trace.passes has no {', '.join(missing)}")
    files = {n: base / listed[n] for n in sorted(need)}  # an absolute path stays
    passes = {n: read(p, n) for n, p in files.items()}
    size = passes["beauty"].shape[:2]
    for n, a in passes.items():
        if a.shape[:2] != size:
            raise Fault(f"pass {n}: size {a.shape[1]}x{a.shape[0]} differs from beauty {size[1]}x{size[0]}")
    return passes, files["beauty"]


def check_people(spec, trace):
    """Refuse a person without a licence, or a standing adult whose head is far from the horizon."""
    for i, p in enumerate(spec.get("people") or []):
        if not str(p.get("license") or "").strip():
            raise Fault(f"people[{i}] {Path(str(p.get('asset'))).name}: no license")
    rows = trace.get("people") or []
    if spec.get("people") and not rows:
        raise Fault("trace has no people: render the spec again with the people in it")
    cam_h = trace.get("eye_above_ground_m") or EYE_M
    tol = abs(cam_h - EYE_M) + HORIZON_TOL_M
    for i, p in enumerate(rows):
        who = f"trace.people[{i}] {Path(str(p.get('asset'))).name}"
        at, height = p.get("at") or [], p.get("height") or p.get("height_m")
        if len(at) < 3 or not height:
            raise Fault(f"{who}: the trace gives no feet position [x, y, z] or no height")
        standing = height >= ADULT_MIN_M and not any(s in str(p.get("activity", "")).lower() for s in NOT_STANDING)
        off = trace["frame"]["eye"][2] - (at[2] + EYE_OF_HEIGHT * height)
        if standing and abs(off) > tol:
            raise Fault(f"{who}: head is {off:+.2f} m from the horizon (limit {tol:.2f} m for a camera "
                        f"{cam_h:.2f} m above ground); check height_m and the ground under the feet")


def over(base, rgba):
    a = rgba[..., 3:]
    return base * (1 - a) + rgba[..., :3] * a


def far_land(path, cam, plate, north_deg):
    """RGBA of the site photo as the camera sees it. A 360 photo gives its land only; its sky is cut away."""
    photo = Image.open(path).convert("RGB")
    if abs(photo.width / photo.height - 2) < 0.05:
        a = np.asarray(photo, np.float32) / 255
        pano = np.dstack((a, site_plate.rgba(a)[..., 3]))  # the mask only: plate.py grades warm
        return plate_view(pano, cam, plate.get("rotation_deg", 0), north_deg)
    k = max(cam.w / photo.width, cam.h / photo.height)  # a flat photo fills the frame
    photo = photo.resize((math.ceil(photo.width * k), math.ceil(photo.height * k)))
    a = np.asarray(photo.crop((0, 0, cam.w, cam.h)), np.float32) / 255
    return np.dstack((a, np.ones((cam.h, cam.w), np.float32)))


def licences(spec, trace):
    assets = [{"asset": p["asset"], "license": p["license"]} for p in spec.get("people") or []]
    assets += [{"asset": a["id"], "license": a.get("license")} for a in trace.get("assets_used") or []]
    unrecorded = [a["asset"] for a in assets if not a["license"]]
    plate = (spec.get("site") or {}).get("plate")
    if plate:
        unrecorded.append("site plate")  # the spec has no licence key for the user's site photo
    return {"assets": assets, "unrecorded": unrecorded}


def run(spec_path, trace_path, haze=1.0, override=None):
    spec_path, trace_path = Path(spec_path), Path(trace_path)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    check_people(spec, trace)
    passes, beauty = load_passes(spec, trace, trace_path.parent)
    h, w = passes["beauty"].shape[:2]
    tag = beauty.stem.removesuffix(".beauty")
    out = trace_path.parent / f"{tag}-layers"
    manifest = out / "manifest.json"
    sha = hashlib.sha256(beauty.read_bytes()).hexdigest()
    old = json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else {}
    turn = old.get("round", 0) + 1 if old.get("beauty_sha256") == sha else 1
    if turn > MAX_ROUNDS and not override:
        raise Fault(f"{MAX_ROUNDS} composite rounds are used for this render; stop and report, or --override")

    mist = passes.get("mist")
    if mist is None:
        mist = (passes["depth"] - HAZE_DEPTH_M[0]) / (HAZE_DEPTH_M[1] - HAZE_DEPTH_M[0])
    image, alpha, ones = passes["beauty"], passes["alpha"], np.ones((h, w), np.float32)
    layers = [("sky", np.dstack((image, ones)))]  # back to front; the render sky stays under the photo land
    plate = (spec.get("site") or {}).get("plate")
    if plate:
        src = spec_path.parent / plate["path"]
        if not src.is_file():
            raise Fault(f"site.plate.path is missing: {src}")
        land = far_land(src, Camera(trace["frame"], w, h), plate, spec["site"].get("north_deg", 0))
        land[..., 3] *= 1 - alpha
        layers.append(("plate", land))
    layers.append(("render", np.dstack((image, alpha))))
    k = np.clip(mist, 0, 1) * HAZE_MAX * haze * alpha
    layers.append(("haze", np.dstack((np.broadcast_to(HAZE_RGB, image.shape), k))))

    out.mkdir(exist_ok=True)
    flat, listed = np.zeros((h, w, 3), np.float32), []
    for i, (role, rgba) in enumerate(layers):
        flat = over(flat, rgba)
        name = f"{i:02d}-{role}.png"
        Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(out / name)
        listed.append({"file": name, "role": role, "blend": "normal"})
    final = trace_path.parent / f"{tag}-hero.png"
    Image.fromarray((grade.apply(flat) * 255 + 0.5).astype(np.uint8)).save(final)
    manifest.write_text(json.dumps({"layers": listed, "final": final.name, "grade": "3body-render grade.py",
                                    "round": turn, "override": override, "beauty_sha256": sha,
                                    "haze": haze}, indent=1), encoding="utf-8")
    (out / "licenses.json").write_text(json.dumps(licences(spec, trace), indent=1), encoding="utf-8")
    return {"ok": True, "final": str(final), "dir": str(out), "round": turn}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("trace")
    ap.add_argument("--haze", type=float, default=1.0)
    ap.add_argument("--override")
    a = ap.parse_args(argv)
    try:
        print(json.dumps(run(a.spec, a.trace, a.haze, a.override)))
    except Fault as e:
        print(f"FAULT {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
