"""render_spec.json: one engine-free description of a render, checked before Rhino or Blender runs (R1).

    py -3 render_spec.py check spec.json          exit 1 and a list of faults, else 0
    py -3 render_spec.py normalize spec.json [-o out.json]   defaults filled, lens names resolved to mm

Keys: version, engine (rhino|blender), model, output {dir, width, height, format?}, views [{name, camera,
vertical_correction?}], mood, sun? {lat, lon, datetime, tz}, materials {layer: preset}, extras [], quality?.
camera.source: "named_view" (+ name, taken from the model) or "explicit" (+ eye, target, lens | lens_mm).
Presets (moods, materials, lenses, extras) are data in ../data; this file holds no design knowledge."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
ENGINES = {"rhino": {".3dm"}, "blender": {".3dm", ".glb", ".gltf", ".fbx", ".obj", ".blend"}}
FORMATS = ("png", "exr", "jpg")
QUALITIES = ("preview", "final")
PIXELS = (256, 16000)
LENS_MM = (10, 200)


def load_data(root=DATA):
    read = lambda n: {k: v for k, v in json.loads((root / f"{n}.json").read_text(encoding="utf-8")).items()
                      if not k.startswith("_")}
    return {"moods": read("moods"), "materials": read("materials"), "lenses": read("lenses"),
            "extras": read("extras")["allowed"]}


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
    if "sun" in spec:
        bad += _sun(spec["sun"]) if isinstance(spec["sun"], dict) else ["sun must be an object"]
    for layer, mat in (spec.get("materials") or {}).items():
        if mat not in data["materials"]:
            bad.append(f"material {mat!r} for layer {layer!r} is not in materials.json")
    bad += [f"extra {x!r} is not an allowed extra ({', '.join(data['extras'])})"
            for x in spec.get("extras", []) if x not in data["extras"]]
    if spec.get("quality", "preview") not in QUALITIES:
        bad.append(f"quality must be one of {QUALITIES}")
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
