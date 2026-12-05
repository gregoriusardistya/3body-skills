"""Project profile and probe for 3body-render (S1a). Pure: no Rhino or Blender import.

Profile `<model dir>/project.json` (the model is the .glb or .3dm in `<project>/_render-3body/`):
    {"context": [layer globs], "ignore": [layer globs], "location": {"lat", "lon", "elevation_m"},
     "north_deg": deg, "purpose": "presentation" | "design-check", "data": {file: overrides}}
Probe `<model stem>.probe.json` beside the model: facts only (per layer box, footprint area, count, object
boxes in metres; units, up axis, north, location, source file and its sha256). rhino_export and the Blender
backend write it. resolve() reads both and returns the layer roles and the boxes that framing uses.
Spec keys win over the profile: `purpose`, and `project` {same keys as the profile}.
Fail safe: when no context is declared, every layer is subject; a big layer gives a suggestion and
`framing_warning`, never a decision."""
import fnmatch
import hashlib
import json
from pathlib import Path

PROFILE = "project.json"
KEYS = {"context", "ignore", "location", "north_deg", "purpose", "data"}
TRIM = (0.02, 0.98)  # object centres outside these percentiles (x, y) leave the box
TRIM_MIN = 20  # fewer objects: no trim
BIG = 4.0  # one layer footprint > BIG x the rest -> context suggestion


_SHA = globals().get("_SHA", {})  # (path, size, mtime_ns) -> digest; kept through importlib.reload
# (blender_client.render_code reloads this module every round), so a reused round does not read the model again


def sha256(path, block=1 << 20):
    st = Path(path).stat()
    key = (str(Path(path).resolve()), st.st_size, st.st_mtime_ns)
    if key not in _SHA:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(block), b""):
                h.update(chunk)
        _SHA[key] = h.hexdigest()
    return _SHA[key]


def probe_path(model):
    return Path(model).with_suffix(".probe.json")


def _union(boxes):
    if not boxes:
        return None
    return [min(b[i] for b in boxes) for i in range(3)] + [max(b[i] for b in boxes) for i in range(3, 6)]


def _area(b):
    return (b[3] - b[0]) * (b[4] - b[1])


def build_probe(objects, units, up, north_deg, location, source, sha):
    """objects: [(layer path, (x0, y0, z0, x1, y1, z1) in metres)]."""
    layers = {}
    for layer, box in objects:
        layers.setdefault(layer, []).append([round(float(v), 3) for v in box])
    out = {}
    for name, boxes in sorted(layers.items()):
        box = _union(boxes)
        out[name] = {"box": box, "area": round(_area(box), 2), "count": len(boxes), "objects": boxes}
    return {"version": 1, "units": units, "up": up, "north_deg": north_deg, "location": location,
            "source": str(source), "model_sha256": sha, "layers": out}


def write_probe(model, probe):
    p = probe_path(model)
    p.write_text(json.dumps(probe, ensure_ascii=False), encoding="utf-8")
    return p


def check_project(p):
    """Faults of a profile or of spec `project`; empty means good."""
    if not isinstance(p, dict):
        return ["project must be an object"]
    bad = [f"project.{k} is unknown ({', '.join(sorted(KEYS))})" for k in sorted(set(p) - KEYS)]
    for k in ("context", "ignore"):
        if k in p and not (isinstance(p[k], list) and all(isinstance(g, str) for g in p[k])):
            bad.append(f"project.{k} must list layer globs")
    loc = p.get("location")
    if loc is not None:
        ok = isinstance(loc, dict) and isinstance(loc.get("lat"), (int, float)) and isinstance(loc.get("lon"), (int, float))
        if not ok or not (-90 <= loc["lat"] <= 90 and -180 <= loc["lon"] <= 180):
            bad.append("project.location needs lat -90..90 and lon -180..180 (elevation_m optional)")
    if "north_deg" in p and not isinstance(p["north_deg"], (int, float)):
        bad.append("project.north_deg must be a number (degrees from model +Y to north, counter-clockwise)")
    if "data" in p and not isinstance(p["data"], dict):
        bad.append("project.data must be {data file: overrides}")
    return bad


def load_profile(model):
    p = Path(model).parent / PROFILE
    prof = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    bad = check_project(prof)
    if bad:
        raise ValueError(f"{p}: " + "; ".join(bad))
    return prof, (p if p.is_file() else None)


def _pct(vals, q):
    s = sorted(vals)
    i = q * (len(s) - 1)
    lo = int(i)
    return s[lo] + (s[min(lo + 1, len(s) - 1)] - s[lo]) * (i - lo)


def trimmed_box(boxes):
    """Union of object boxes after dropping objects whose x or y centre is outside the 2nd-98th percentile."""
    if len(boxes) >= TRIM_MIN:
        keep = boxes
        for ax in (0, 1):
            c = [(b[ax] + b[ax + 3]) / 2 for b in boxes]
            lo, hi = _pct(c, TRIM[0]), _pct(c, TRIM[1])
            keep = [b for b in keep if lo <= (b[ax] + b[ax + 3]) / 2 <= hi]
        boxes = keep
    return _union(boxes)


def _role(layer, ctx, ign):
    match = lambda globs: any(fnmatch.fnmatchcase(layer, g) for g in globs)
    return "ignore" if match(ign) else "context" if match(ctx) else "subject"


def _suggest(layers):
    """One layer whose footprint is > BIG x the footprint of all other layers together."""
    if len(layers) < 2:
        return None
    big = max(layers, key=lambda n: layers[n]["area"])
    rest = _union([layers[n]["box"] for n in layers if n != big])
    if layers[big]["area"] > BIG * max(_area(rest), 1e-9):
        return {"context": [big], "reason": f"footprint {layers[big]['area']:.0f} m2 > {BIG:g} x the other layers "
                                              f"({_area(rest):.0f} m2); add it to project.json context if it is context"}
    return None


def resolve(model, spec=None):
    """Context: purpose, location, north_deg, units, roles {layer: subject|context|ignore}, subject_box,
    context_box, suggestion, warnings, profile path."""
    spec = spec or {}
    prof, where = load_profile(model)
    over = spec.get("project") or {}
    bad = check_project(over)
    if bad:
        raise ValueError("spec project: " + "; ".join(bad))
    cfg = {**prof, **over}
    warnings, probe = [], None
    pp = probe_path(model)
    if pp.is_file():
        probe = json.loads(pp.read_text(encoding="utf-8"))
        src = Path(probe.get("source", ""))
        if not src.is_file():
            warnings.append("probe_source_missing")
        elif sha256(src) != probe.get("model_sha256"):
            warnings.append("probe_stale")
    else:
        warnings.append("probe_missing")
    layers = (probe or {}).get("layers", {})
    roles = {n: _role(n, cfg.get("context", []), cfg.get("ignore", [])) for n in layers}
    suggestion = None
    if not cfg.get("context"):
        suggestion = _suggest({n: l for n, l in layers.items() if roles[n] != "ignore"})
        if suggestion:
            warnings.append("framing_warning")
    boxes = lambda role: trimmed_box([b for n, l in layers.items() if roles[n] == role for b in l["objects"]])
    return {"purpose": spec.get("purpose") or cfg.get("purpose") or "presentation",
            "location": cfg.get("location", (probe or {}).get("location")),
            "north_deg": cfg.get("north_deg", (probe or {}).get("north_deg")),
            "units": (probe or {}).get("units"), "up": (probe or {}).get("up"),
            "roles": roles, "subject_box": boxes("subject"), "context_box": boxes("context"),
            "suggestion": suggestion, "warnings": warnings, "data": cfg.get("data", {}),
            "profile": str(where) if where else None}
