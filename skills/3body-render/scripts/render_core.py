"""Engine-free maths shared by every render backend (R2): sun position, two-point camera, lights, materials, trace.

Pure Python, no Rhino or Blender imports, so Rhino Cycles and Blender read the same numbers from one spec."""
import hashlib
import math
import platform
from datetime import datetime, timezone
from pathlib import Path

SENSOR_HALF_W_MM = 18.0  # full-frame 36 mm width; lens_mm is the 35 mm-equivalent focal length


def sun_position(lat, lon, local_iso, tz):
    """(elevation_deg, azimuth_deg clockwise from north) for local time with hour offset tz (NOAA approximation)."""
    t = datetime.fromisoformat(local_iso)
    doy = t.timetuple().tm_yday
    hour = t.hour + t.minute / 60 + t.second / 3600
    g = 2 * math.pi / 365 * (doy - 1 + (hour - tz - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    tst = hour * 60 + eqt + 4 * lon - 60 * tz
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cz = max(-1.0, min(1.0, math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)))
    el = 90 - math.degrees(math.acos(cz))
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(decl) * math.cos(la))) + 180
    return round(el, 3), round(az % 360, 3)


def camera_frame(cam, aspect, vertical_correction=True):
    """Explicit camera → {eye, target, lens_mm, shift_y}. With correction the view is aimed level (verticals stay
    vertical, as a shift lens does) and shift_y moves the frame up in units of the frame's half-height."""
    eye, tgt, lens = list(cam["eye"]), list(cam["target"]), cam["lens_mm"]
    if not vertical_correction:
        return {"eye": eye, "target": tgt, "lens_mm": lens, "shift_y": 0}
    horiz = math.hypot(tgt[0] - eye[0], tgt[1] - eye[1])
    if horiz < 1e-9:
        raise ValueError("camera looks straight up/down; vertical correction needs a horizontal direction")
    tan_half_h = SENSOR_HALF_W_MM / lens / aspect
    shift = ((tgt[2] - eye[2]) / horiz) / tan_half_h
    return {"eye": eye, "target": [tgt[0], tgt[1], eye[2]], "lens_mm": lens, "shift_y": shift}


def lights(spec, data):
    """Mood preset with the sun override (lat/lon/datetime) applied; colour and strength stay from the preset.
    The sun azimuth is turned from compass to model frame with site.north_deg (else project.north_deg):
    degrees from model +Y to north, counter-clockwise. azimuth_deg is then clockwise from model +Y."""
    mood = dict(data["moods"][spec["mood"]])
    sun = dict(mood["sun"]) if mood.get("sun") else None
    if sun is not None and "sun" in spec:
        s = spec["sun"]
        sun["elevation_deg"], sun["azimuth_deg"] = sun_position(s["lat"], s["lon"], s["datetime"], s.get("tz", 0))
    north = (spec.get("site") or {}).get("north_deg", (spec.get("project") or {}).get("north_deg"))
    mood["north"] = {"deg": north or 0.0, "source": "assumption: model +Y is north" if north is None else "spec"}
    if sun is not None:
        sun["compass_azimuth_deg"] = sun["azimuth_deg"]
        sun["azimuth_deg"] = round((sun["azimuth_deg"] - (north or 0.0)) % 360, 3)
    mood["sun"] = sun
    return mood


def material_plan(spec, data):
    """{layer: PBR preset}; '*' is the fallback for unmapped layers. A mood may force one material (studio clay)."""
    forced = data["moods"][spec["mood"]].get("override_materials")
    if forced:
        return {"*": data["materials"][forced]}
    plan = {layer: data["materials"][name] for layer, name in (spec.get("materials") or {}).items()}
    if plan:  # no spec materials: unmapped layers keep the model's own imported material
        plan["*"] = data["materials"]["clay"]
    plan.update({f"{GENERATED}::{part}": data["materials"][name] for part, name in GENERATED_MATERIALS.items()})
    plan.update({f"{GENERATED}::bark::{t['bark']}": data["materials"][t["bark"]]  # bark preset per tree type
                 for t in data.get("trees", {}).values() if t.get("bark")})
    return plan


GENERATED = "3BODY RENDER"
GENERATED_MATERIALS = {"bark": "bark", "leaf": "leaf", "ground_cover": "ground-cover", "people": "clothing-dark", "path": "path-soil",
                      "ground": "forest-floor"}


def material_for_layer(plan, full_path):
    """The plan entry with the longest layer-path prefix of full_path (whole path segments), else '*'."""
    best = max((k for k in plan if k != "*" and (full_path == k or full_path.startswith(k + "::"))),
               key=len, default="*")
    return plan.get(best)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def vertical_error_px(points):
    """Horizontal drift in pixels between the screen projections of a world-vertical segment."""
    (x0, _), (x1, _) = points
    return abs(x1 - x0)


def trace(spec, engine_version, extra=None, sha=None):
    """What was rendered and with what, so the image can be made again. sha: the model hash the backend has
    already (a 300 MB model takes about 6 s to hash); None hashes the model here."""
    model = Path(spec["model"])
    if sha is None and model.is_file():
        sha = hashlib.sha256(model.read_bytes()).hexdigest()
    return {"spec": spec, "model_sha256": sha, "engine_version": engine_version, "python": platform.python_version(),
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **(extra or {})}


def output_path(spec, view_name):
    """PNG path of one view. A preview goes to round<N>.png (or preview-<view>.png), a final to final-<tag>.png
    (or final-<view>.png); with more than one view the view name follows. An existing final is never replaced."""
    out, views = spec["output"], spec.get("views") or [{}]
    final = spec.get("quality", "preview") == "final"
    label = out.get("tag") if final else (f"{out['round']}" if out.get("round") is not None else None)
    stem = (f"final-{label}" if final else f"round{label}") if label else f"{'final' if final else 'preview'}-{view_name}"
    if label and len(views) > 1:
        stem += f"-{view_name}"
    png = Path(out["dir"]) / f"{stem}.png"
    if stem.startswith("final-") and png.exists():
        raise FileExistsError(f"{png} is a final render; give output.tag a new value")
    return png


COMPUTE_ORDER = ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL")  # Cycles GPU back ends, best first


def pick_compute_type(available):
    """First Cycles GPU back end in COMPUTE_ORDER that the list offers, else None (render on the CPU)."""
    return next((t for t in COMPUTE_ORDER if t in available), None)


def kelvin_rgb(k):
    """Linear-ish RGB 0..1 of a black body at k kelvin (Tanner Helland fit), for light colour."""
    t = k / 100
    r = 1.0 if t <= 66 else min(1, max(0, 329.698727446 * (t - 60) ** -0.1332047592 / 255))
    g = (99.4708025861 * math.log(t) - 161.1195681661) if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 1.0 if t >= 66 else (0.0 if t <= 19 else (138.5177312231 * math.log(t - 10) - 305.0447927307) / 255)
    return (round(r, 4), round(min(1, max(0, g / 255)), 4), round(min(1, max(0, b)), 4))


def shift_as_sensor_fraction(shift_y, aspect):
    """camera_frame shift_y (in half-heights) as a fraction of the sensor width, for engines with lens shift."""
    return shift_y / (2 * aspect) if aspect >= 1 else shift_y / 2
