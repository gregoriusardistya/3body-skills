"""Fast planting: all scatter points find their surface in one numpy pass, and each asset is one point mesh
with a Geometry Nodes "Instance on Points" modifier, not one object per plant.

top_surface() gives the same answer as a ray down at each point (the highest triangle wins), so a road, a roof
or water above a lawn keeps the point free. Seed, density, heights and variant picks follow the spec rules."""
import math
import os
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatchcase

import numpy as np

import planting
import render_core as rc

PAIRS = 500_000  # point-triangle tests per numpy batch; batches run on threads (numpy frees the GIL)


def _runs(start, count):
    """Concatenation of range(start[i], start[i] + count[i])."""
    return np.repeat(start - np.cumsum(count) + count, count) + np.arange(count.sum())


def top_surface(tris, pts, cell=1.0):
    """tris (M, 3, 3), pts (N, 2). Return (z, triangle index) of the highest triangle under or over each point;
    the index is -1 where there is none."""
    z, hit = np.full(len(pts), -np.inf), np.full(len(pts), -1)
    if not len(pts) or not len(tris):
        return z, hit
    lo = pts.min(0)
    cells = ((pts - lo) // cell).astype(np.int64)
    nx, ny = cells.max(0) + 1
    ids = cells[:, 0] * ny + cells[:, 1]
    order = np.argsort(ids, kind="stable")
    first = np.searchsorted(ids[order], np.arange(nx * ny + 1))
    a = np.floor((tris[:, :, :2].min(1) - lo) / cell)
    b = np.floor((tris[:, :, :2].max(1) - lo) / cell)
    keep = np.flatnonzero((b >= 0).all(1) & (a < (nx, ny)).all(1))
    a = np.clip(a[keep], 0, (nx - 1, ny - 1)).astype(np.int64)
    b = np.clip(b[keep], 0, (nx - 1, ny - 1)).astype(np.int64)
    columns = b[:, 0] - a[:, 0] + 1
    row = np.repeat(np.arange(len(keep)), columns)  # one span of points per triangle and grid column
    col = _runs(a[:, 0], columns)
    begin = first[col * ny + a[row, 1]]
    count = first[col * ny + b[row, 1] + 1] - begin
    tri, begin, count = keep[row][count > 0], begin[count > 0], count[count > 0]
    ends = np.cumsum(count)
    cuts = np.searchsorted(ends, np.arange(PAIRS, ends[-1] if len(ends) else 0, PAIRS))
    def batch(part):
        t, p = np.repeat(tri[part], count[part]), order[_runs(begin[part], count[part])]
        v = tris[t]
        e1, e2, d = v[:, 1] - v[:, 0], v[:, 2] - v[:, 0], pts[p] - v[:, 0, :2]
        det = e1[:, 0] * e2[:, 1] - e2[:, 0] * e1[:, 1]
        with np.errstate(divide="ignore", invalid="ignore"):
            u = (d[:, 0] * e2[:, 1] - e2[:, 0] * d[:, 1]) / det
            w = (e1[:, 0] * d[:, 1] - d[:, 0] * e1[:, 1]) / det
        inside = (det != 0) & (u >= -1e-9) & (w >= -1e-9) & (u + w <= 1 + 1e-9)
        t, p = t[inside], p[inside]
        h = v[inside, 0, 2] + u[inside] * e1[inside, 2] + w[inside] * e2[inside, 2]
        return p, h, t

    parts = [part for part in np.split(np.arange(len(tri)), cuts) if len(part)]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for p, h, t in pool.map(batch, parts):  # merge in order on this thread
            best = np.lexsort((h, p))
            best = best[np.append(p[best][1:] != p[best][:-1], True)] if len(best) else best
            best = best[h[best] > z[p[best]]]
            z[p[best]], hit[p[best]] = h[best], t[best]
    return z, hit


COVER = 0.08


def _face_points(tris, normal, use, area, per_m2, seed):
    """(point, triangle index) spread by real area over the triangles `use` inside the plan box `area`."""
    centre = tris[use].mean(1)[:, :2]
    use = use[((centre >= area[:2]) & (centre <= area[2:])).all(1)]
    size = np.linalg.norm(normal[use], axis=1) / 2
    total = size.sum()
    count = min(int(total * per_m2), planting.MAX_SCATTER)
    if not count:
        return []
    rng = np.random.default_rng(seed)
    at = np.searchsorted(np.cumsum(size), (np.arange(count) + rng.random(count)) / count * total)
    tri = use[np.minimum(at, len(use) - 1)]
    u, v = np.sqrt(rng.random(count))[:, None], rng.random(count)[:, None]
    p = tris[tri, 0] * (1 - u) + tris[tri, 1] * (u * (1 - v)) + tris[tri, 2] * (u * v)
    return list(zip(p, tri))


def _near(tris, layer, wanted, found, cfg):
    """(point, triangle, distance) for the pairs that have a surface of a `wanted` layer within cfg within_m in
    plan, at about the same height (dz_m). `fade` 0..1 removes more points farther from that surface."""
    if not found:
        return []
    turn = np.arange(8) * math.pi / 4
    ring = np.stack([np.cos(turn), np.sin(turn)], 1) * cfg["within_m"]
    steps = np.array([0.25, 0.5, 0.75, 1.0])  # nearest ring first: it gives the distance to the edge
    probe = (steps[:, None, None] * ring).reshape(-1, 2)
    pts = np.array([p for p, _ in found])
    up = np.flatnonzero(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])[:, 2] > 0)

    def seen(xy):
        """(z, True where the top surface is a wanted layer). Soil under a road is not wanted there."""
        z, tri = top_surface(tris[up], xy)
        return z, (tri >= 0) & wanted[layer[up[np.maximum(tri, 0)]]]
    # coarse cells of within_m first: only a point with a wanted layer two cells around it gets the ring test
    size = cfg["within_m"]
    lo = pts[:, :2].min(0) - 2 * size
    nx, ny = ((pts[:, :2].max(0) - lo) // size).astype(int) + 3
    cells = np.stack(np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij"), -1).reshape(-1, 2)
    mask = np.pad(seen(lo + (cells + 0.5) * size)[1].reshape(nx, ny), 2)
    cx, cy = (((pts[:, :2] - lo) // size).astype(int) + 2).T
    close = np.any([mask[cx + i, cy + j] for i in range(-2, 3) for j in range(-2, 3)], axis=0)
    found, pts = [f for f, k in zip(found, close) if k], pts[close]
    if not found:
        return []
    z, hit = seen((pts[:, None, :2] + probe).reshape(-1, 2))
    hit &= np.abs(z - np.repeat(pts[:, 2], len(probe))) <= cfg.get("dz_m", 0.6)
    rings = hit.reshape(len(found), len(steps), -1).any(2)
    dist = np.where(rings.any(1), steps[rings.argmax(1)] * cfg["within_m"], np.inf)
    drop = cfg.get("fade", 0.0) * (rings.argmax(1) / (len(steps) - 1))
    luck = np.array([planting.point_rng(0, f[0][0], f[0][1], "fade").random() for f in found])
    return [(p, i, float(d)) for (p, i), d, k in zip(found, dist, rings.any(1) & (luck >= drop)) if k]


def surface(tris, names, rules, seed, clear, keep_off=()):
    """Instances for the scatter rules (fields: see planting.py). names[i] is the layer of triangle i.
    A rule with `faces` or `near` that puts no plant is a fault. A plant on top of its layer is removed when a
    keep_off surface is within COVER m below it: soil that is level with a road is under the road in the picture."""
    out = []
    if not rules or not len(tris):
        return out
    normal = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    seen = tris[normal[:, 2] > 0], np.flatnonzero(normal[:, 2] > 0)  # an underside is never the top surface
    length = np.linalg.norm(normal, axis=1)
    slope = np.degrees(np.arccos(np.clip(normal[:, 2] / np.where(length, length, 1), -1, 1)))
    layers = sorted(set(names))
    layer = np.searchsorted(layers, names)

    def match(globs):
        return np.array([any(fnmatchcase(name, g) for g in globs) for name in layers])
    for n, r in enumerate(rules):
        on = match(r["on"])
        lo, hi = r.get("slope_deg", (0.0, 53.13))
        fits = (slope >= lo) & (slope <= hi) & (length > 0)
        if r.get("faces"):  # steep faces have no plan area: a ray from above cannot find them
            found = _face_points(tris, normal, np.flatnonzero(fits & on[layer]), r["area"], r["per_m2"], seed + n)
            if found:  # a side face inside a road slab or below the next terrace is buried: leaves poke through
                front = np.array([p[:2] + 0.05 * normal[i, :2] / length[i] for p, i in found])
                above, _ = top_surface(seen[0], front)
                found = [f for f, h in zip(found, above) if h <= f[0][2] + 0.03]
        else:
            pts = r.get("points") or planting.grid_points(r["area"], r["per_m2"], seed + n)
            z, tri = top_surface(seen[0], np.array(pts, float).reshape(-1, 2))
            tri = np.where(tri >= 0, seen[1][np.maximum(tri, 0)], -1)
            found = [((pts[i][0], pts[i][1], z[i]), tri[i])
                     for i in np.flatnonzero((tri >= 0) & fits[tri] & on[layer[tri]])]
        else_off = match(keep_off) & ~on if keep_off else None
        if found and else_off is not None and else_off.any() and not r.get("faces") and "points" not in r:
            under, under_tri = top_surface(seen[0][else_off[layer[seen[1]]]], np.array([p[:2] for p, _ in found]))
            found = [f for f, h, k in zip(found, under, under_tri) if k < 0 or h < f[0][2] - COVER]
        if r.get("near"):
            found = _near(tris, layer, match(r["near"]["layers"]), found, r["near"])
        else:
            found = [(p, i, None) for p, i in found]
        if not found and (r.get("faces") or r.get("near")):
            raise ValueError(f"planting: scatter rule {n} on {r['on']} (faces/near) put no plant")
        for p, i, edge_m in found:
            x, y, z = float(p[0]), float(p[1]), float(p[2])
            salt = f"{n}|{z:.3f}" if r.get("faces") else n
            rng = planting.point_rng(seed, x, y, salt)
            h = rng.uniform(*r["height_m"])
            pick, turn = rng.choice(r["ids"]), rng.uniform(0, 2 * math.pi)
            if clear and h > 1.5 and "points" not in r and planting.blocks_view(x, y, h, *clear):
                continue
            item = {"id": pick, "at": [x, y, z - r.get("sink_m", 0.0)], "height": h, "turn": turn,
                    "kind": "face" if r.get("faces") else "edge" if r.get("near") else "top"}
            if r.get("faces"):
                item["layer"] = layers[layer[i]]
            if edge_m is not None:
                item["edge_m"] = edge_m
            if "lean_deg" in r:  # tip the plant to the outward side of the face: past 90 it hangs down
                item["tilt"] = math.radians(r["lean_deg"] + rng.uniform(-15, 15))
                item["turn"] = math.atan2(normal[i, 0], -normal[i, 1]) + rng.uniform(-0.25, 0.25)
            out.append(item)
    return out


def summary(inst):
    """Site dressing numbers for the trace: plants on steep faces (per layer) and in edge strips."""
    by = {}
    for it in inst:
        if it["kind"] == "face":
            by[it["layer"]] = by.get(it["layer"], 0) + 1
    edge = [it["edge_m"] for it in inst if "edge_m" in it]
    return {"face": sum(by.values()), "faces_by_layer": by, "edge": len(edge), "edge_max_m": max(edge, default=0.0)}


def ground(inst, tris, names, keep_off, reach=1.0):
    """Put each moved plant on the surface below its new point. Remove it where that surface is a keep_off layer
    (road, paving, water), is missing, or is more than `reach` m from the model height (roof, wall top, drop)."""
    moved = [it for it in inst if it.get("moved")]
    if not moved:
        return inst
    z, tri = top_surface(tris, np.array([it["at"][:2] for it in moved]))
    gone = set()
    for it, h, i in zip(moved, z, tri):
        if i < 0 or abs(h - it["at"][2]) > reach or any(fnmatchcase(names[i], g) for g in keep_off):
            gone.add(id(it))
        else:
            it["at"] = [*it["at"][:2], float(h)]
    return [it for it in inst if id(it) not in gone]


def groups(inst, variants, seed):
    """{id: [(instance, variant index)]}. variants: {id: number of variants n}. The sources of an asset are n near
    variants and then n far variants (LOD), so a far instance takes index + n."""
    out = {}
    for it in inst:
        n = variants[it["id"]]
        k = planting.point_rng(seed, *it["at"][:2], f"variant|{it['id']}").randrange(n)
        out.setdefault(it["id"], []).append((it, k + n if it.get("far") else k))
    return out


def scene_triangles():
    """[bpy] (M, 3, 3) world triangles of the model and the generated ground, and the layer of each triangle.
    Library trees and people are left out: their triangles fill the memory, and plants can stand below them."""
    import bpy
    deps, meshes, tris, names = bpy.context.evaluated_depsgraph_get(), {}, [], []
    for inst in deps.object_instances:
        obj = inst.object
        owner = inst.parent.name if inst.parent else obj.name
        if obj.type != "MESH" or owner.startswith(rc.GENERATED + " assets"):
            continue
        if obj.data.as_pointer() not in meshes:
            me = obj.data
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            loops = np.empty(len(me.loop_triangles) * 3, np.int32)
            me.loop_triangles.foreach_get("vertices", loops)
            meshes[me.as_pointer()] = co.reshape(-1, 3)[loops].reshape(-1, 3, 3).astype(float)
        m = np.array(inst.matrix_world)
        world = meshes[obj.data.as_pointer()] @ m[:3, :3].T + m[:3, 3]
        if np.linalg.det(m[:3, :3]) < 0:  # a mirrored object keeps its face direction
            world = world[:, ::-1]
        tris.append(world)
        names += [obj.name.split("|")[0]] * len(world)
    return (np.concatenate(tris) if tris else np.empty((0, 3, 3))), names


def _modifier_group(name, collection):
    """[bpy] Node group: instance child `variant` of the collection on each point, with `tilt`, `turn` and `height`."""
    import bpy
    g = bpy.data.node_groups.new(name, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    new, link = g.nodes.new, g.links.new
    src, out = new("NodeGroupInput"), new("NodeGroupOutput")
    put, info, turn = new("GeometryNodeInstanceOnPoints"), new("GeometryNodeCollectionInfo"), new("ShaderNodeCombineXYZ")
    info.inputs["Collection"].default_value = collection
    info.inputs["Separate Children"].default_value = True
    put.inputs["Pick Instance"].default_value = True

    def attribute(key, kind):
        n = new("GeometryNodeInputNamedAttribute")
        n.data_type = kind
        n.inputs["Name"].default_value = key
        return n.outputs["Attribute"]
    link(src.outputs[0], put.inputs["Points"])
    link(info.outputs[0], put.inputs["Instance"])
    link(attribute("variant", "INT"), put.inputs["Instance Index"])
    link(attribute("tilt", "FLOAT"), turn.inputs["X"])  # Euler XYZ: first the lean, then the turn
    link(attribute("turn", "FLOAT"), turn.inputs["Z"])
    link(turn.outputs[0], put.inputs["Rotation"])
    link(attribute("height", "FLOAT"), put.inputs["Scale"])
    link(put.outputs[0], out.inputs[0])
    return g


def points(target, name, sources, rows):
    """[bpy] One object in `target` that instances the variant objects `sources` on the rows (instance, variant).
    A source stands on the origin with height 1; its copy goes in a collection that is not in the scene."""
    import bpy
    holder = bpy.data.collections.new(f"{target.name} {name} variants")
    for k, (src, unit) in enumerate(sources):
        e = src.copy()
        e.name, e.parent = f"{holder.name} {k:03d}", None  # Collection Info orders the children by name
        e.hide_render = e.hide_viewport = False
        e.matrix_world = unit
        holder.objects.link(e)
    me = bpy.data.meshes.new(f"{target.name}::{name}")
    me.from_pydata([it["at"] for it, _ in rows], [], [])
    for key, kind, values in (("variant", "INT", [v for _, v in rows]),
                              ("turn", "FLOAT", [it["turn"] for it, _ in rows]),
                              ("tilt", "FLOAT", [it.get("tilt", 0.0) for it, _ in rows]),
                              ("height", "FLOAT", [it["height"] for it, _ in rows])):
        me.attributes.new(key, kind, "POINT").data.foreach_set("value", values)
    obj = bpy.data.objects.new(me.name, me)
    obj.modifiers.new("plants", "NODES").node_group = _modifier_group(me.name, holder)
    target.objects.link(obj)


def release():
    """[bpy] Free the linked meshes that no plant uses (other variants, LODs, assets of the round before),
    with their objects and the collections that held them, so a later link loads them complete again."""
    import bpy
    local = [o for o in bpy.data.objects if not o.library]
    need = {o.data for o in local if o.type == "MESH"}
    for o in local:
        if o.instance_collection:
            need |= {c.data for c in o.instance_collection.all_objects if c.type == "MESH"}
    drop = {m for m in bpy.data.meshes if m.library and m not in need}
    objs = [o for o in bpy.data.objects if o.library and o.type == "MESH" and o.data in drop]
    gone = set(objs)
    cols = [c for c in bpy.data.collections if c.library and gone & set(c.all_objects)]
    bpy.data.batch_remove(list(drop) + objs + cols)


def purge(prefix):
    """[bpy] Remove the point meshes, node groups and variant collections of the round before."""
    import bpy
    old = [c for c in bpy.data.collections if c.name.startswith(prefix) and c.name.endswith(" variants")]
    bpy.data.batch_remove([o for c in old for o in c.objects] + old
                          + [d for blocks in (bpy.data.meshes, bpy.data.node_groups)
                             for d in blocks if d.name.startswith(prefix) and not d.users])
