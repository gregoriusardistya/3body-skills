"""Replace proxy planting with library assets. The model gives positions and heights (rhino_export.export_live
writes them); the spec gives, per layer glob, which library assets stand there. No asset ids in the plugin.

spec["planting"] = {"placements": <json>, "layers": {glob: {"ids": [asset id], "per": 1, "spread_m": 0,
"height_scale": 1, "max_height_m": None}}, "seed": 0, "clear_eye_m": 2,
"scatter": [{"on": [layer glob], "ids": [...], "per_m2": n, "height_m": [lo, hi], "area": [x0, y0, x1, y1], "sink_m": 0}]}
`scatter` puts assets on the surface of the `on` layers (grass that stands out of the lawn, a tree line on the hills):
a point counts only when the first surface under it is one of those layers, so roads, paving and water stay free."""
import json
import math
import random
import re
from fnmatch import fnmatchcase
from pathlib import Path


LOOSE_PARTS = ("branch", "leaves", "needle", "twig", "dead", "flattened", "geometry_nodes", "_geometry_")


def pick_variants(names):
    """An asset file is a set: variants side by side, each in several LODs, plus loose parts. Return one name
    per variant (its most detailed LOD). Placing the whole set at one point makes dark blobs and rows."""
    whole = [n for n in names if not any(p in n.lower() for p in LOOSE_PARTS)]
    whole = [n for n in whole if not (n.endswith("_geo") and n[:-4] in whole)] or list(names)
    best = {}
    for n in sorted(whole):
        m = re.fullmatch(r"(.*)_LOD(\d)", n)
        base, lod = (m.group(1), int(m.group(2))) if m else (n, 0)
        if base not in best or lod < best[base][0]:
            best[base] = (lod, n)
    return sorted(n for _, n in best.values())


def instance(col, rng, at, height, turn, name, cache):
    """[bpy] A copy (shared mesh) of one variant of the linked collection, scaled to height, standing at `at`."""
    import bpy
    from mathutils import Matrix, Vector
    if col.name_full not in cache:
        meshes = {o.name: o for o in col.objects if o.type == "MESH"} or {o.name: o for o in col.all_objects
                                                                           if o.type == "MESH"}
        cache[col.name_full] = [meshes[n] for n in pick_variants(list(meshes))]
    src = rng.choice(cache[col.name_full])
    _, rot, scale = src.matrix_world.decompose()
    own = Matrix.LocRotScale(None, rot, scale)
    pts = [own @ Vector(c) for c in src.bound_box]
    lo, hi = min(p.z for p in pts), max(p.z for p in pts)
    s = height / max(hi - lo, 0.02)
    cx, cy = (min(p.x for p in pts) + max(p.x for p in pts)) / 2, (min(p.y for p in pts) + max(p.y for p in pts)) / 2
    e = src.copy()
    e.name, e.parent = name, None
    e.hide_render = e.hide_viewport = False
    stand = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(s, 4)
    e.matrix_world = stand @ Matrix.Translation((-cx, -cy, -lo)) @ own
    return e


def rule_for(rules, layer):
    """The rule of the longest glob that matches the layer path, or None."""
    hits = [g for g in rules if fnmatchcase(layer, g)]
    return rules[max(hits, key=len)] if hits else None


def blocks_view(x, y, h, eye, target, radius):
    """A plant blocks the view when its crown (about 0.6 h wide) reaches the eye, or when it is tall (> 2.5 m)
    and stands in the sight corridor of the first 70 % toward the target."""
    if math.dist((x, y), eye) < radius + 0.6 * h:
        return True
    dx, dy = target[0] - eye[0], target[1] - eye[1]
    t = ((x - eye[0]) * dx + (y - eye[1]) * dy) / ((dx * dx + dy * dy) or 1)
    off = math.dist((x, y), (eye[0] + t * dx, eye[1] + t * dy))
    return h > 2.5 and 0 < t < 0.7 and off < radius + 0.6 * h


def plan(placements, rules, seed=0, keep_clear=None):
    """[{id, at, height, turn}] for each mapped placement. keep_clear: (eye xy, target xy, radius m)."""
    rng, out = random.Random(seed), []
    for p in placements:
        r = rule_for(rules, p["layer"])
        if not r:
            continue
        for _ in range(r.get("per", 1)):
            d = r.get("spread_m", 0.0)
            x, y, z = p["at"]
            x, y = x + rng.uniform(-d, d), y + rng.uniform(-d, d)
            h = p["height"] * r.get("height_scale", 1.0) * rng.uniform(0.85, 1.15)
            h = min(h, r.get("max_height_m") or h)
            pick, turn = rng.choice(r["ids"]), rng.uniform(0, 2 * math.pi)
            if keep_clear and blocks_view(x, y, h, *keep_clear):
                continue
            out.append({"id": pick, "at": [x, y, z], "height": h, "turn": turn})
    return out


MAX_SCATTER = 60000


def grid_points(area, per_m2, seed=0):
    """Jittered grid over [x0, y0, x1, y1] with about per_m2 points per m2, at most MAX_SCATTER."""
    x0, y0, x1, y1 = area
    rng = random.Random(seed)
    per_m2 = min(per_m2, MAX_SCATTER / max((x1 - x0) * (y1 - y0), 1e-6))
    step = 1 / math.sqrt(per_m2)
    nx, ny = int((x1 - x0) / step), int((y1 - y0) / step)
    return [(x0 + (i + rng.random()) * step, y0 + (j + rng.random()) * step)
            for i in range(nx) for j in range(ny)][:MAX_SCATTER]


def _surface(scene, rules, seed, clear):
    """[bpy] Instances for the scatter rules, on the first surface under each grid point."""
    import bpy
    from mathutils import Vector
    deps, rng, out = bpy.context.evaluated_depsgraph_get(), random.Random(seed), []
    for n, r in enumerate(rules):
        for x, y in grid_points(r["area"], r["per_m2"], seed + n):
            hit, at, normal, _, obj, _ = scene.ray_cast(deps, Vector((x, y, 1000)), Vector((0, 0, -1)))
            if not hit or normal.z < 0.6 or not any(fnmatchcase(obj.name.split("|")[0], g) for g in r["on"]):
                continue
            h = rng.uniform(*r["height_m"])
            pick, turn = rng.choice(r["ids"]), rng.uniform(0, 2 * math.pi)
            if clear and h > 1.5 and blocks_view(x, y, h, *clear):
                continue
            out.append({"id": pick, "at": [x, y, at.z - r.get("sink_m", 0.0)], "height": h, "turn": turn})
    return out


def apply(scene, spec, catalogue, collection_of, parent_name, lap=lambda name: None):
    """[bpy] Link each asset once and instance it. collection_of(entry) -> (collection, native height, base z).
    Return {id: count}; an unknown id is a fault. lap(name) records the time of each of the three stages."""
    import bpy
    cfg = spec.get("planting")
    if not cfg:
        return {}
    placements = json.loads(Path(cfg["placements"]).read_text(encoding="utf-8"))
    cam = spec["views"][0]["camera"]
    clear = (tuple(cam["eye"][:2]), tuple(cam["target"][:2]), cfg.get("clear_eye_m", 2.0))
    inst = _surface(scene, cfg.get("scatter", []), cfg.get("seed", 0), clear)  # before any instance exists
    lap("planting_raycast")
    inst += plan(placements, cfg["layers"], cfg.get("seed", 0), clear)
    lap("planting_plan")
    ids = {i["id"] for i in inst}
    entries = {i: catalogue.get(i) if catalogue else None for i in ids}
    missing = sorted(i for i, e in entries.items() if e is None)
    if missing:
        raise ValueError(f"planting: assets not in the library: {missing}")
    col_out = bpy.data.collections.new(parent_name)
    scene.collection.children.link(col_out)
    cols, variants, count, rng = {}, {}, {}, random.Random(cfg.get("seed", 0))
    for it in inst:
        aid = it["id"]
        if aid not in cols:
            cols[aid] = collection_of(entries[aid])[0]
        col_out.objects.link(instance(cols[aid], rng, it["at"], it["height"], it["turn"],
                                      f"{parent_name}::{aid}", variants))
        count[aid] = count.get(aid, 0) + 1
    lap("planting_instance")
    return count
