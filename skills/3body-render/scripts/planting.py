"""Replace proxy planting with library assets. The model gives positions and heights (rhino_export.export_live
writes them); the spec gives, per layer glob, which library assets stand there. No asset ids in the plugin.
A plant that `spread_m` moves takes the height of the surface below it and is removed on a `keep_off` layer.

spec["planting"] = {"placements": <json>, "layers": {glob: {"ids": [asset id], "per": 1, "spread_m": 0,
"height_scale": 1, "max_height_m": None}}, "seed": 0, "clear_eye_m": 2, "lod_far_m": 40, "keep_off": [layer glob],
"scatter": [{"on": [layer glob], "ids": [...], "per_m2": n, "height_m": [lo, hi], "area": [x0, y0, x1, y1], "sink_m": 0}]}
`scatter` puts assets on the surface of the `on` layers (grass that stands out of the lawn, a tree line on the hills):
a point counts only when the first surface under it is one of those layers, so roads, paving and water stay free.
Each random value comes from the seed and the position of the plant, so one point more or less does not change the
other plants. A plant farther than `lod_far_m` from each camera uses the least detailed LOD of its asset."""
import json
import math
import random
import re
from fnmatch import fnmatchcase
from pathlib import Path


LOOSE_PARTS = ("branch", "leaves", "needle", "twig", "trunk", "dead", "flattened", "geometry_nodes", "_geometry_")


def lod_pairs(names):
    """An asset file is a set: variants side by side, each in several LODs, plus loose parts. Return
    (most detailed name, least detailed name) per variant. Placing the whole set at one point makes dark blobs."""
    whole = [n for n in names if not any(p in n.lower() for p in LOOSE_PARTS)]
    whole = [n for n in whole if not (n.endswith("_geo") and n[:-4] in whole)] or list(names)
    lods = {}
    for n in sorted(whole):
        m = re.fullmatch(r"(.*)_LOD(\d)", n)
        base, lod = (m.group(1), int(m.group(2))) if m else (n, 0)
        lods.setdefault(base, {})[lod] = n
    return sorted((v[min(v)], v[max(v)]) for v in lods.values())


def pick_variants(names):
    """One name per variant: its most detailed LOD."""
    return [near for near, _ in lod_pairs(names)]


def variants_of(col):
    """[bpy] The variant objects of a linked asset collection."""
    meshes = {o.name: o for o in col.objects if o.type == "MESH"} or {o.name: o for o in col.all_objects
                                                                       if o.type == "MESH"}
    return [meshes[n] for n in pick_variants(list(meshes))]


def sources_for(entry, collection_of, need):
    """[bpy] (near variants, far variants) of one asset. need: (a near plant exists, a far plant exists).
    An asset with LODs links only the objects that the plants use: a full tree set holds millions of polygons.
    An asset without LODs links its collection, as before."""
    import bpy
    names = []
    with bpy.data.libraries.load(entry["blend_path"], link=True) as (src, dst):
        if any(re.search(r"_LOD\d$", n) for n in src.objects):
            pairs = [(n if need[0] else f, f if need[1] else n) for n, f in lod_pairs(list(src.objects))]
            names = sorted({n for pair in pairs for n in pair})
            dst.objects = list(names)
    if not names:
        found = variants_of(collection_of(entry)[0])
        return found, found
    got = dict(zip(names, dst.objects))
    return [got[n] for n, _ in pairs], [got[f] for _, f in pairs]


def mark_far(inst, eyes, far_m):
    """Set instance["far"]: the plant is farther than far_m from each camera eye (plan view)."""
    for it in inst:
        it["far"] = min(math.dist(it["at"][:2], e) for e in eyes) > far_m


def unit_matrix(src):
    """[bpy] The matrix that puts a variant on the origin, centred, with height 1."""
    from mathutils import Matrix, Vector
    _, rot, scale = src.matrix_world.decompose()
    own = Matrix.LocRotScale(None, rot, scale)
    pts = [own @ Vector(c) for c in src.bound_box]
    lo, hi = min(p.z for p in pts), max(p.z for p in pts)
    cx, cy = (min(p.x for p in pts) + max(p.x for p in pts)) / 2, (min(p.y for p in pts) + max(p.y for p in pts)) / 2
    return Matrix.Scale(1 / max(hi - lo, 0.02), 4) @ Matrix.Translation((-cx, -cy, -lo)) @ own


def instance(col, rng, at, height, turn, name, cache):
    """[bpy] A copy (shared mesh) of one variant of the linked collection, scaled to height, standing at `at`."""
    from mathutils import Matrix
    if col.name_full not in cache:
        cache[col.name_full] = variants_of(col)
    src = rng.choice(cache[col.name_full])
    e = src.copy()
    e.name, e.parent = name, None
    e.hide_render = e.hide_viewport = False
    stand = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(height, 4)
    e.matrix_world = stand @ unit_matrix(src)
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


def point_rng(seed, x, y, salt=""):
    """The random sequence of one point: the same position gives the same values in each round."""
    return random.Random(f"{seed}|{salt}|{x:.3f}|{y:.3f}")


def plan(placements, rules, seed=0, keep_clear=None):
    """[{id, at, height, turn}] for each mapped placement. keep_clear: (eye xy, target xy, radius m)."""
    out = []
    for p in placements:
        r = rule_for(rules, p["layer"])
        if not r:
            continue
        for k in range(r.get("per", 1)):
            rng = point_rng(seed, *p["at"][:2], f"{p['layer']}|{k}")
            d = r.get("spread_m", 0.0)
            x, y, z = p["at"]
            x, y = x + rng.uniform(-d, d), y + rng.uniform(-d, d)
            h = p["height"] * r.get("height_scale", 1.0) * rng.uniform(0.85, 1.15)
            h = min(h, r.get("max_height_m") or h)
            pick, turn = rng.choice(r["ids"]), rng.uniform(0, 2 * math.pi)
            if keep_clear and blocks_view(x, y, h, *keep_clear):
                continue
            out.append({"id": pick, "at": [x, y, z], "height": h, "turn": turn, "moved": d > 0})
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


def apply(scene, spec, catalogue, collection_of, parent_name, lap=lambda name: None):
    """[bpy] Link each asset once and make one point object per asset (scatter.points). collection_of(entry) -> (collection, native height, base z).
    Return {id: count}; an unknown id is a fault. lap(name) records the time of each of the three stages."""
    import bpy
    import scatter
    cfg = spec.get("planting")
    if not cfg:
        return {}
    placements = json.loads(Path(cfg["placements"]).read_text(encoding="utf-8"))
    cam = spec["views"][0]["camera"]
    clear = (tuple(cam["eye"][:2]), tuple(cam["target"][:2]), cfg.get("clear_eye_m", 2.0))
    scatter.purge(parent_name)
    tris, names = scatter.scene_triangles()
    inst = scatter.surface(tris, names, cfg.get("scatter", []), cfg.get("seed", 0), clear)
    lap("planting_raycast")
    inst += scatter.ground(plan(placements, cfg["layers"], cfg.get("seed", 0), clear), tris, names,
                           cfg.get("keep_off", []))
    lap("planting_plan")
    ids = {i["id"] for i in inst}
    entries = {i: catalogue.get(i) if catalogue else None for i in ids}
    missing = sorted(i for i, e in entries.items() if e is None)
    if missing:
        raise ValueError(f"planting: assets not in the library: {missing}")
    col_out = bpy.data.collections.new(parent_name)
    scene.collection.children.link(col_out)
    mark_far(inst, [tuple(v["camera"]["eye"][:2]) for v in spec["views"]], cfg.get("lod_far_m", 40.0))
    sources, counts = {}, {}
    for a in sorted(ids):
        far = {i["far"] for i in inst if i["id"] == a}
        near_set, far_set = sources_for(entries[a], collection_of, (False in far, True in far))
        counts[a] = len(near_set)
        sources[a] = [(o, unit_matrix(o)) for o in near_set + far_set]
    rows = scatter.groups(inst, counts, cfg.get("seed", 0))
    for aid, found in rows.items():
        scatter.points(col_out, aid, sources[aid], found)
    scatter.release()
    lap("planting_instance")
    return {aid: len(found) for aid, found in rows.items()}
