"""Replace proxy planting with library assets. The model gives positions and heights (rhino_export.export_live
writes them); the spec gives, per layer glob, which library assets stand there. No asset ids in the plugin.
A plant that `spread_m` moves takes the height of the surface below it and is removed on a `keep_off` layer.

spec["planting"] = {"placements": <json>, "layers": {glob: {"ids": [asset id], "per": 1, "spread_m": 0,
"height_scale": 1, "max_height_m": None}}, "seed": 0, "clear_eye_m": 2, "lod_far_m": 40, "keep_off": [layer glob],
"scatter": [{"on": [layer glob], "ids": [...], "per_m2": n, "height_m": [lo, hi], "area": [x0, y0, x1, y1], "sink_m": 0}]}
Optional scatter fields: "slope_deg": [lo, hi] (0 flat, 90 vertical; default 0..53), "faces": true (spread by real
area over the faces, for banks and risers), "lean_deg" (with faces: tip to the outward side, over 90 hangs down),
"near": {"layers": [glob], "within_m": w, "dz_m": 0.6, "fade": 0..1} (a strip along the edge to those layers,
thinner away from it), "points": [[x, y]]
(exact places in place of area and per_m2, for a tree that frames the picture).
`scatter` puts assets on the surface of the `on` layers (grass that stands out of the lawn, a tree line on the hills):
a point counts only when the first surface under it is one of those layers, so roads, paving and water stay free.
Each random value comes from the seed and the position of the plant, so one point more or less does not change the
other plants. A plant farther than `lod_far_m` from each camera, or outside each picture, uses the least detailed LOD."""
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


def usable(near_set, far_set, aid):
    """[bpy] Drop the preview planes of an asset file (1 or 2 faces: height 0 makes them kilometres wide).
    A material with an image node without an image renders magenta: that asset is a fault."""
    keep = [i for i, o in enumerate(near_set) if len(o.data.polygons) > 2 and len(far_set[i].data.polygons) > 2]
    near_set, far_set = [near_set[i] for i in keep], [far_set[i] for i in keep]
    if not keep:
        raise ValueError(f"planting: asset {aid} has no usable variant")
    mats = {s.material for o in near_set + far_set for s in o.material_slots if s.material and s.material.node_tree}
    bad = sorted(m.name for m in mats for n in m.node_tree.nodes
                 if n.type == "TEX_IMAGE" and n.image is None and any(out.is_linked for out in n.outputs))
    if bad:
        raise ValueError(f"planting: asset {aid} has materials without an image: {sorted(set(bad))}")
    return near_set, far_set


def mark_far(inst, cameras, far_m, close_m=10.0, margin_deg=8.0):
    """Set instance["far"]: no camera needs the full detail of the plant. For each camera (eye, target, lens_mm)
    the plant is farther than far_m, or it is past close_m and its crown is fully outside the picture."""
    views = [(e[:2], math.atan2(t[1] - e[1], t[0] - e[0]), math.atan(18.0 / mm) if mm else math.pi)
             for e, t, mm in cameras]  # 18 mm: half of the 36 mm sensor width

    def needs(it, eye, aim, half):
        d = math.dist(it["at"][:2], eye)
        if d > far_m:
            return False
        if d <= close_m:
            return True
        off = abs((math.atan2(it["at"][1] - eye[1], it["at"][0] - eye[0]) - aim + math.pi) % (2 * math.pi) - math.pi)
        return off - math.atan2(0.4 * it.get("height", 0.0), d) <= half + math.radians(margin_deg)
    for it in inst:
        it["far"] = not any(needs(it, *v) for v in views)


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


def plan(placements, rules, seed=0, keep_clear=None, keep_model_view=False):
    """[{id, at, height, turn, moved, source}] for each mapped placement. keep_clear: (eye xy, target xy, radius m)."""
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
            if keep_clear:
                if keep_model_view:
                    if math.dist((x, y), keep_clear[0]) < keep_clear[2]:
                        continue
                elif blocks_view(x, y, h, *keep_clear):
                    continue
            out.append({"id": pick, "at": [x, y, z], "height": h, "turn": turn, "moved": d > 0, "source": "model"})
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


def apply(scene, spec, catalogue, collection_of, parent_name, lap=lambda name: None, report=None):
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
    inst = scatter.surface(tris, names, cfg.get("scatter", []), cfg.get("seed", 0), clear, cfg.get("keep_off", []))
    lap("planting_raycast")
    if report is not None:
        report.update(scatter.summary(inst))
    inst += scatter.ground(
        plan(placements, cfg["layers"], cfg.get("seed", 0), clear, bool(cfg.get("keep_model_view", False))),
        tris, names, cfg.get("keep_off", []), reach=float(cfg.get("reach_m", 1.0)))
    lap("planting_plan")
    ids = {i["id"] for i in inst}
    entries = {i: catalogue.get(i) if catalogue else None for i in ids}
    missing = sorted(i for i, e in entries.items() if e is None)
    if missing:
        raise ValueError(f"planting: assets not in the library: {missing}")
    col_out = bpy.data.collections.new(parent_name)
    scene.collection.children.link(col_out)
    mark_far(inst, [(v["camera"]["eye"], v["camera"]["target"], v["camera"].get("lens_mm")) for v in spec["views"]],
             cfg.get("lod_far_m", 40.0))
    sources, counts = {}, {}
    for a in sorted(ids):
        far = {i["far"] for i in inst if i["id"] == a}
        near_set, far_set = usable(*sources_for(entries[a], collection_of, (False in far, True in far)), a)
        counts[a] = len(near_set)
        sources[a] = [(o, unit_matrix(o)) for o in near_set + far_set]
    rows = scatter.groups(inst, counts, cfg.get("seed", 0))
    for aid, found in rows.items():
        scatter.points(col_out, aid, sources[aid], found)
    scatter.release()
    lap("planting_instance")
    return {aid: len(found) for aid, found in rows.items()}
