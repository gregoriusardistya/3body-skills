"""render_spec.json: one engine-free description of a render, checked before Rhino or Blender runs (R1).

    py -3 render_spec.py check spec.json          exit 1 and a list of faults, else 0
    py -3 render_spec.py normalize spec.json [-o out.json]   defaults filled, lens names resolved to mm

Keys: version, engine (rhino|blender), model, output {dir, width, height, format?}, views [{name, camera,
vertical_correction?}], mood, purpose?, project?, sun? {lat, lon, datetime, tz}, site? {north_deg}, materials {layer: preset}, extras [], quality?, scene?, assets? {hdri, res, textures {preset: id}}.
camera.source: "named_view" (+ name, taken from the model) or "explicit" (+ eye, target, lens | lens_mm).
Presets (moods, materials, lenses, extras) are data in ../data; this file holds no design knowledge."""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import asset_library as al  # noqa: E402
import passes
import people
import project as pj  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"
ENGINES = {"rhino": {".3dm"}, "blender": {".3dm", ".glb", ".gltf", ".fbx", ".obj", ".blend"}}
FORMATS = ("png", "exr", "jpg")
QUALITIES = ("preview", "final")
PIXELS = (256, 16000)
LENS_MM = (10, 200)


FILES = ("moods", "materials", "lenses", "extras", "trees", "assets", "framing")


def _merge(base, over):
    if not (isinstance(base, dict) and isinstance(over, dict)):
        return over
    return {**base, **{k: _merge(base.get(k), v) for k, v in over.items()}}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def load_data(root=DATA, project=None):
    """One loader: plugin data/<file>.json, then the user overlay <LOCALAPPDATA>/3body/<file>.json,
    then the project profile data.<file> (project.json or spec project). Later layers win, dicts merge."""
    user, proj = al.config_dir(), (project or {}).get("data", {})
    out = {}
    for n in FILES:
        merged = _merge(_merge(_read(root / f"{n}.json"), _read(user / f"{n}.json")), proj.get(n, {}))
        out[n] = {k: v for k, v in merged.items() if not k.startswith("_")}
    out["extras"] = out["extras"]["allowed"]
    return out


SCENE_EXTRA = {"trees": "trees", "ground_cover": "vegetation", "people": "people", "path": "path",
               "ground_smooth": "ground-texture"}


def _area(name, a):
    ok = isinstance(a, list) and len(a) == 4 and all(isinstance(v, (int, float)) for v in a) and a[0] < a[2] and a[1] < a[3]
    return [] if ok else [f"scene.{name}.area must be [x0, y0, x1, y1] with x0 < x1 and y0 < y1"]


def _scene(spec, data):
    """scene adds geometry that is not in the model, so each part needs its word in extras."""
    scene, bad = spec.get("scene") or {}, []
    for key, extra in SCENE_EXTRA.items():
        if key in scene and extra not in spec.get("extras", []):
            bad.append(f"scene.{key} needs '{extra}' in extras")
    for key in set(scene) - set(SCENE_EXTRA) - {"ground_layers"}:
        bad.append(f"scene.{key} is not a scene part ({', '.join(SCENE_EXTRA)}, ground_layers)")
    if any(k in scene for k in SCENE_EXTRA) and not scene.get("ground_layers"):
        bad.append("scene.ground_layers must name the terrain layers that extras stand on")
    if "trees" in scene:
        t = scene["trees"]
        bad += [f"tree species {s!r} is not in trees.json" for s in t.get("species", []) if s not in data["trees"]]
        bad += _area("trees", t.get("area"))
        if not isinstance(t.get("spacing_m"), (int, float)) or t["spacing_m"] < 1:
            bad.append("scene.trees.spacing_m must be 1 m or more")
        if not all(isinstance(a, list) and len(a) == 2 and all(isinstance(v, (int, float)) for v in a) for a in t.get("at", [])):
            bad.append("scene.trees.at must list [x, y] points")
    p = scene.get("path")
    if p is not None and not (isinstance(p, dict) and len(p.get("points", [])) >= 2 and p.get("width_m", 0) > 0):
        bad.append("scene.path needs points [[x, y], ...] (two or more) and width_m > 0")
    if "ground_smooth" in scene:
        g = scene["ground_smooth"]
        bad += _area("ground_smooth", g.get("area"))
        if not (0.25 <= g.get("cell_m", 1.0) <= 5 and 0 < g.get("radius_m", 2.0) <= 10):
            bad.append("scene.ground_smooth needs cell_m 0.25..5 and radius_m 0..10")
    if "ground_cover" in scene:
        bad += _area("ground_cover", scene["ground_cover"].get("area"))
        h = scene["ground_cover"].get("height_m", [0.12, 0.45])
        if not (isinstance(h, list) and len(h) == 2 and 0 < h[0] < h[1] <= 2):
            bad.append("scene.ground_cover.height_m must be [low, high] with 0 < low < high <= 2")
    return bad


ASSET_KEYS = {"hdri", "res", "textures", "library"}


def check_assets(assets, data):
    """assets {hdri?, res?, textures?}: Poly Haven ids (see polyhaven.py); textures are keyed by material preset."""
    bad = [f"assets.{k} is unknown" for k in set(assets) - ASSET_KEYS]
    ids = ([("hdri", assets["hdri"])] if "hdri" in assets else []) + list((assets.get("textures") or {}).items())
    bad += [f"assets id {i!r} must be lower-case letters, digits and _" for _, i in ids
            if not (isinstance(i, str) and re.fullmatch(r"[A-Za-z0-9_]+", i))]
    bad += [f"assets.textures key {m!r} is not in materials.json" for m in (assets.get("textures") or {})
            if m not in data["materials"]]
    lib = assets.get("library")
    if lib is not None:  # the user's own library (asset_library.py): {root?, ids? {role: asset id}}
        if not isinstance(lib, dict) or set(lib) - {"root", "ids"}:
            bad.append("assets.library takes only root and ids")
        elif not isinstance(lib.get("root", ""), str) or not isinstance(lib.get("ids", {}), dict):
            bad.append("assets.library.root must be a string and ids an object")
        else:
            bad += [f"assets.library.ids key {k!r} is not a role in data/assets.json" for k in lib.get("ids", {})
                    if k not in data["assets"]["roles"]]
    if assets.get("res", "2k") not in ("1k", "2k", "4k"):
        bad.append("assets.res must be 1k, 2k or 4k")
    return bad


def check_planting(cfg):
    """planting {placements, layers {glob: {ids, per?, spread_m?, height_scale?, max_height_m?}}} (planting.py)."""
    if cfg is None:
        return []
    if not isinstance(cfg, dict) or not isinstance(cfg.get("layers"), dict):
        return ["planting needs placements and layers"]
    bad = [] if Path(str(cfg.get("placements"))).is_file() else ["planting.placements file does not exist"]
    bad += [f"planting.layers[{g!r}] needs ids" for g, r in cfg["layers"].items()
            if not (isinstance(r, dict) and r.get("ids"))]
    faults = []
    for i, r in enumerate(cfg.get("scatter", [])):  # "points" gives exact places in place of area and density
        need = ("on", "ids", "height_m") + (() if isinstance(r, dict) and r.get("points") else ("per_m2", "area"))
        if not (isinstance(r, dict) and all(r.get(k) for k in need)):
            faults.append(f"planting.scatter[{i}] needs {', '.join(need)}")
    return bad + faults


def _vec3(v):
    return isinstance(v, (list, tuple)) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)


def _camera(i, cam, data):
    where = f"views[{i}].camera"
    if not isinstance(cam, dict) or cam.get("source") not in ("named_view", "explicit"):
        return [f"{where} needs source 'named_view' or 'explicit' (no guessed cameras)"]
    if cam["source"] == "named_view":
        return [] if cam.get("name") else [f"{where} named_view needs the Rhino view name"]
    bad = [f"{where}.{k} must be [x, y, z]" for k in ("eye", "target") if not _vec3(cam.get(k))]
    if not bad and list(cam["eye"]) == list(cam["target"]):
        bad.append(f"{where} eye and target are the same point")
    if "lens" in cam and cam["lens"] not in data["lenses"]:
        bad.append(f"{where}.lens {cam['lens']!r} is not in lenses.json")
    elif "lens_mm" in cam and not (isinstance(cam["lens_mm"], (int, float)) and LENS_MM[0] <= cam["lens_mm"] <= LENS_MM[1]):
        bad.append(f"{where}.lens_mm must be {LENS_MM[0]}..{LENS_MM[1]}")
    elif "lens" not in cam and "lens_mm" not in cam:
        bad.append(f"{where} explicit camera needs lens or lens_mm")
    h = cam.get("eye_height_m")
    if h is not None and not (isinstance(h, (int, float)) and 0.3 <= h <= 50):
        bad.append(f"{where}.eye_height_m must be 0.3..50 m above the ground layers")
    return bad


def _sun(sun):
    bad = []
    if not isinstance(sun.get("lat"), (int, float)) or not -90 <= sun["lat"] <= 90:
        bad.append("sun.lat must be -90..90")
    if not isinstance(sun.get("lon"), (int, float)) or not -180 <= sun["lon"] <= 180:
        bad.append("sun.lon must be -180..180")
    try:
        datetime.fromisoformat(str(sun.get("datetime")))
    except ValueError:
        bad.append("sun.datetime must be ISO local time, e.g. 2026-12-02T16:30")
    if not isinstance(sun.get("tz", 0), (int, float)) or not -12 <= sun.get("tz", 0) <= 14:
        bad.append("sun.tz must be an hour offset -12..14")
    return bad


def check(spec, data=None):
    """List of faults; empty means an engine may render this spec."""
    data = data or load_data()
    bad = [f"missing key {k}" for k in ("engine", "model", "output", "views", "mood") if k not in spec]
    if bad:
        return bad
    engine = spec["engine"]
    if engine not in ENGINES:
        bad.append(f"engine {engine!r} must be one of {sorted(ENGINES)}")
    model = Path(str(spec["model"]))
    if not model.is_file():
        bad.append(f"model file not found: {model}")
    elif engine in ENGINES and model.suffix.lower() not in ENGINES[engine]:
        bad.append(f"engine {engine} reads {', '.join(sorted(ENGINES[engine]))}, not {model.suffix}")
    out = spec["output"] if isinstance(spec["output"], dict) else {}
    if not out.get("dir"):
        bad.append("output.dir is missing")
    for k in ("width", "height"):
        if not isinstance(out.get(k), int) or not PIXELS[0] <= out[k] <= PIXELS[1]:
            bad.append(f"output.{k} must be an integer {PIXELS[0]}..{PIXELS[1]}")
    q = spec.get("quality", "preview")
    if "round" in out and (q == "final" or not isinstance(out["round"], int) or out["round"] < 0):
        bad.append("output.round (integer >= 0) names a preview round; a final uses output.tag")
    if "tag" in out and (q != "final" or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(out["tag"]))):
        bad.append("output.tag (a-z, 0-9, -) names a final render; a preview uses output.round")
    if "samples" in out and not (isinstance(out["samples"], int) and 1 <= out["samples"] <= 4096):
        bad.append("output.samples must be an integer 1..4096")
    if out.get("format", "png") not in FORMATS:
        bad.append(f"output.format must be one of {FORMATS}")
    views = spec["views"] if isinstance(spec["views"], list) else []
    if not views:
        bad.append("views must list at least one view")
    names = [v.get("name") for v in views]
    bad += [f"views[{i}] needs a name" for i, n in enumerate(names) if not n]
    bad += [f"duplicate view name {n!r}" for n in sorted({n for n in names if n and names.count(n) > 1})]
    for i, v in enumerate(views):
        bad += _camera(i, v.get("camera"), data)
    if spec["mood"] not in data["moods"]:
        bad.append(f"mood {spec['mood']!r} is not in moods.json ({', '.join(data['moods'])})")
    if "purpose" in spec and spec["purpose"] not in data["framing"]:
        bad.append(f"purpose {spec['purpose']!r} is not in framing.json ({', '.join(data['framing'])})")
    if "project" in spec:
        bad += pj.check_project(spec["project"])
    if "site" in spec:
        bad += check_site(spec["site"])
    if "sun" in spec:
        bad += _sun(spec["sun"]) if isinstance(spec["sun"], dict) else ["sun must be an object"]
    for layer, mat in (spec.get("materials") or {}).items():
        if mat not in data["materials"]:
            bad.append(f"material {mat!r} for layer {layer!r} is not in materials.json")
    bad += [f"extra {x!r} is not an allowed extra ({', '.join(data['extras'])})"
            for x in spec.get("extras", []) if x not in data["extras"]]
    bad += _scene(spec, data)
    bad += check_assets(spec.get("assets") or {}, data)
    bad += check_planting(spec.get("planting"))
    bad += people.check(spec.get("people")) + passes.check(out.get("passes"))
    if spec.get("quality", "preview") not in QUALITIES:
        bad.append(f"quality must be one of {QUALITIES}")
    return bad


def check_site(site):
    """site {north_deg?, plate? {path, rotation_deg?, strength?, warm?, haze?, haze_max?, haze_deg?}}:
    north_deg is from model +Y to true north, counter-clockwise. plate: see plate.py."""
    if not isinstance(site, dict) or set(site) - {"north_deg", "plate"}:
        return ["site must be an object with north_deg and plate only"]
    bad = [] if isinstance(site.get("north_deg", 0), (int, float)) else ["site.north_deg must be a number"]
    if "plate" in site:
        p = site["plate"]
        allowed = {"path", "rotation_deg", "strength", "warm", "haze", "haze_max", "haze_deg"}
        if not isinstance(p, dict) or set(p) - allowed:
            return bad + [f"site.plate supports {', '.join(sorted(allowed))} only"]
        if not Path(str(p.get("path"))).is_file():
            bad.append(f"site.plate.path not found: {p.get('path')}")
        bad += [f"site.plate.{k} must be a number" for k in ("rotation_deg", "strength")
                if k in p and not isinstance(p[k], (int, float))]
        bad += [f"site.plate.{k} must be [r, g, b]" for k in ("warm", "haze")
                if k in p and not _vec3(p[k])]
        if "haze_max" in p and (not isinstance(p["haze_max"], (int, float)) or not 0 <= p["haze_max"] <= 1):
            bad.append("site.plate.haze_max must be 0..1")
        if "haze_deg" in p and (not isinstance(p["haze_deg"], (int, float)) or p["haze_deg"] <= 0):
            bad.append("site.plate.haze_deg must be > 0")
    return bad


def normalize(spec, data=None):
    """Spec with defaults filled and lens names turned into mm. Idempotent; call after check() passes."""
    data = data or load_data()
    spec.setdefault("version", 1)
    spec.setdefault("quality", "preview")
    spec.setdefault("materials", {})
    spec.setdefault("extras", [])
    spec["output"].setdefault("format", "png")
    for v in spec["views"]:
        v.setdefault("vertical_correction", True)
        cam = v["camera"]
        if cam["source"] == "explicit" and "lens" in cam:
            cam["lens_mm"] = data["lenses"][cam["lens"]]["mm"]
    return spec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "normalize"))
    ap.add_argument("spec")
    ap.add_argument("-o", "--out")
    a = ap.parse_args(argv)
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    bad = check(spec)
    if bad:
        print("\n".join(f"FAULT {b}" for b in bad))
        return 1
    if a.cmd == "check":
        print(f"OK {len(spec['views'])} view(s), engine {spec['engine']}, mood {spec['mood']}")
        return 0
    text = json.dumps(normalize(spec), indent=2, ensure_ascii=False)
    Path(a.out).write_text(text, encoding="utf-8") if a.out else print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
