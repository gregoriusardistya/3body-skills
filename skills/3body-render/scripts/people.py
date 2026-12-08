"""People of spec.people: one 3D collection instance or one upright PNG cutout per person, and plants on paving.

spec.people [{asset, kind "3d"|"cutout", at [x, y] | along {layer, count, spacing_m, side, offset_m}, height_m,
face "camera"|deg, activity, license}]. deg is the walking heading, counter-clockwise from model +X.
3d: asset is a library id; its front is -Y. cutout: asset is a PNG path (absolute, or below the library root)."""
import math
import re
from fnmatch import fnmatchcase
from pathlib import Path

KINDS = ("3d", "cutout")
HEIGHT_M = (0.5, 2.3)
MIN_EYE_M = 2.0
DOOR_HIDDEN = 0.25  # largest share of one door that a figure may cover in the picture
FIRST_STATION_M, SCAN_M, STEP_M = 3.0, 15.0, 0.1
ENTRANCE = re.compile(r"pintu|door|entrance|portal", re.I)
PLANT_MIN_M = 0.15  # lower dressing (gravel, grass at a road edge) belongs on paving
EDGE_M = 0.5  # a verge plant may hang over the edge of paving by this much
FACE_TILT = 0.5  # rad; a steeper lean is a face plant of planting.scatter


def _xy(v):
    return isinstance(v, list) and len(v) == 2 and all(isinstance(a, (int, float)) for a in v)


def check(people):
    """List of faults of spec.people."""
    if people is None:
        return []
    if not isinstance(people, list):
        return ["people must be a list"]
    bad, seen = [], set()
    for i, p in enumerate(people):
        k = f"people[{i}]"
        if not isinstance(p, dict) or not isinstance(p.get("asset"), str):
            bad.append(f"{k} needs an asset string")
            continue
        if p.get("kind") not in KINDS:
            bad.append(f"{k}.kind must be one of {KINDS}")
        if not isinstance(p.get("license"), str) or not p["license"].strip():
            bad.append(f"{k}.license is missing: an asset with no recorded licence is not placed")
        if not isinstance(p.get("height_m"), (int, float)) or not HEIGHT_M[0] <= p["height_m"] <= HEIGHT_M[1]:
            bad.append(f"{k}.height_m must be {HEIGHT_M[0]}..{HEIGHT_M[1]}")
        face = p.get("face", "camera")
        if face != "camera" and not isinstance(face, (int, float)):
            bad.append(f"{k}.face must be 'camera' or degrees")
        a = p.get("along")
        if ("at" in p) == (a is not None):
            bad.append(f"{k} needs at or along, not both")
        elif a is None:
            bad += [] if _xy(p["at"]) else [f"{k}.at must be [x, y]"]
        elif not (isinstance(a, dict) and isinstance(a.get("layer"), str) and isinstance(a.get("count"), int)
                  and 1 <= a["count"] <= 40 and a.get("spacing_m", 0) > 0 and a.get("side") in ("left", "right")
                  and a.get("offset_m", -1) >= 0):
            bad.append(f"{k}.along needs layer, count 1..40, spacing_m > 0, side left|right, offset_m >= 0")
        if p.get("kind") == "3d":
            if p["asset"] in seen or (isinstance(a, dict) and a.get("count", 1) != 1):
                bad.append(f"{k}: 3d asset {p['asset']!r} stands once; give each person a different variant")
            seen.add(p["asset"])
    return bad


def along_points(on_layer, eye, target, count, spacing_m, side, offset_m):
    """Points on the `side` edge of a surface, seen from the camera: stations every spacing_m ahead of the eye;
    at each, the far end of the first run of the surface to that side, moved offset_m inward."""
    dx, dy = target[0] - eye[0], target[1] - eye[1]
    n = math.hypot(dx, dy)
    fx, fy = dx / n, dy / n
    sx, sy = (-fy, fx) if side == "left" else (fy, -fx)
    out, d = [], FIRST_STATION_M
    while len(out) < count and d < n:
        cx, cy, edge, k = eye[0] + fx * d, eye[1] + fy * d, None, 0
        while k * STEP_M <= SCAN_M:
            t = k * STEP_M
            if on_layer(cx + sx * t, cy + sy * t):
                edge = t
            elif edge is not None:
                break
            k += 1
        if edge is not None:
            t = edge - offset_m
            out.append((cx + sx * t, cy + sy * t))
        d += spacing_m
    return out


def turn(face, at, eye):
    """Z rotation (rad) that points the front (-Y) of an asset to the camera or to a heading in degrees."""
    if face == "camera":
        return math.atan2(eye[0] - at[0], -(eye[1] - at[1]))
    return math.radians(face) + math.pi / 2


def alpha_box(alpha, limit=0.5):
    """(u0, v0, u1, v1) of the opaque part of an alpha array in Blender pixel order (row 0 = bottom)."""
    h, w = alpha.shape
    rows, cols = (alpha > limit).any(1).nonzero()[0], (alpha > limit).any(0).nonzero()[0]
    if not len(rows):
        raise ValueError("cutout has no opaque pixel")
    return cols[0] / w, rows[0] / h, (cols[-1] + 1) / w, (rows[-1] + 1) / h


def entrance(doors, aim_x):
    """[box] of the entrance: of the doors in the frame, the one nearest to the camera target across the picture."""
    seen = [d for d in doors if d[2] - d[0] >= 0.01 and d[2] > 0 and d[0] < 1 and d[3] > 0 and d[1] < 1]
    return sorted(seen, key=lambda d: abs((d[0] + d[2]) / 2 - aim_x))[:1]


def _hidden(box, door):
    w = min(box[2], door[2]) - max(box[0], door[0])
    h = min(box[3], door[3]) - max(box[1], door[1])
    area = (door[2] - door[0]) * (door[3] - door[1])
    return w > 0 and h > 0 and area > 0 and w * h > DOOR_HIDDEN * area


def placement_faults(name, at, eye, box, doors):
    """box and each of doors are (x0, y0, x1, y1) in the camera frame."""
    if math.dist(at[:2], eye[:2]) < MIN_EYE_M:
        return [f"{name} stands closer than {MIN_EYE_M} m to the camera"]
    if box and any(_hidden(box, d) for d in doors):
        r = lambda b: [round(float(v), 3) for v in b]
        return [f"{name} covers the entrance (figure {r(box)}, door {r(doors[0])}, frame share x, y from bottom)"]
    return []


# --- Blender ---------------------------------------------------------------------------------------------

def _bvh(objs):
    from mathutils.bvhtree import BVHTree
    verts, polys = [], []
    for o in objs:
        base = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys) if polys else None


def _down(tree, x, y, top):
    from mathutils import Vector
    hit = tree.ray_cast(Vector((x, y, top)), Vector((0, 0, -1))) if tree else (None,)
    return None if hit[0] is None else hit[0].z


def plants_on(collection_name, objs, layer_of):
    """{paved layer: plants of PLANT_MIN_M or more that stand on it, EDGE_M or more inside the edge} from the planting point objects."""
    import bpy
    from mathutils import Vector
    from render_check import PAVED
    meshes = [o for o in objs if o.type == "MESH"]
    tree, layers = _bvh(meshes), [layer_of(o) for o in meshes for _ in o.data.polygons]  # one name per polygon
    out = {k: 0 for k in layers if PAVED.search(k)}
    col = bpy.data.collections.get(collection_name)
    for o in (col.objects if col and out else []):
        heights = [d.value for d in o.data.attributes["height"].data]
        lean = [d.value for d in o.data.attributes["tilt"].data]
        for v, h, tilt in zip(o.data.vertices, heights, lean):
            if h < PLANT_MIN_M or abs(tilt) > FACE_TILT:  # a plant that hangs on a bank face is not on paving
                continue
            under = []  # the first surface seen from above, at the plant and around it: soil over a road is soil
            for dx, dy in ((0, 0), (EDGE_M, 0), (-EDGE_M, 0), (0, EDGE_M), (0, -EDGE_M)):
                hit = tree.ray_cast(Vector((v.co.x + dx, v.co.y + dy, v.co.z + 3.0)), Vector((0, 0, -1)), 3.3)
                under.append(None if hit[0] is None else layers[hit[2]])
            if all(k in out for k in under):
                out[under[0]] += 1
    return out


def _png(path, root):
    for p in [Path(path)] + ([root / path, root.parent / path] if root else []):
        if p.is_file():
            return p
    raise ValueError(f"cutout not found: {path}")


def _material(name, image=None):
    """Matte alpha material. No image: a soft dark disc (contact shadow) from the UV distance to the centre."""
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    if image:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image, tex.extension = image, "CLIP"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        return m
    # soft dark disc: pure transparent mixed with black by the distance to the centre, so the rim is invisible
    uv, dist, ramp, clear, dark, mix = (nt.nodes.new(n) for n in (
        "ShaderNodeTexCoord", "ShaderNodeVectorMath", "ShaderNodeMapRange", "ShaderNodeBsdfTransparent",
        "ShaderNodeBsdfDiffuse", "ShaderNodeMixShader"))
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (0.5, 0.5, 0)
    nt.links.new(uv.outputs["UV"], dist.inputs[0])
    for i, v in enumerate((0.05, 0.48, 0.65, 0.0), 1):  # distance 0.05..0.48 to opacity 0.65..0
        ramp.inputs[i].default_value = v
    dark.inputs["Color"].default_value = (0, 0, 0, 1)
    nt.links.new(dist.outputs["Value"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(dark.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m


def _quad(col, name, corners, uvs, mat):
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata(corners, [], [tuple(range(len(corners)))])
    layer = me.uv_layers.new()
    for i, uv in enumerate(uvs):
        layer.data[i].uv = uv
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    return o


def _cutout(col, name, path, at, height, eye):
    import bpy
    import numpy as np
    img = bpy.data.images.load(str(path), check_existing=True)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    u0, v0, u1, v1 = alpha_box(px.reshape(h, w, 4)[:, :, 3])
    width = height * (u1 - u0) * w / ((v1 - v0) * h)
    a = turn("camera", at, eye)
    rx, ry = math.cos(a) * width / 2, math.sin(a) * width / 2
    x, y, z = at
    _quad(col, name, [(x - rx, y - ry, z), (x + rx, y + ry, z), (x + rx, y + ry, z + height), (x - rx, y - ry, z + height)],
          [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], _material(name, img))
    return width


def _shadow(col, name, at, width):
    x, y, z = at
    r, z = max(width, 0.4) * 0.6, z + 0.008
    ring = [(math.cos(k * math.pi / 16), math.sin(k * math.pi / 16)) for k in range(32)]
    o = _quad(col, name, [(x + r * c, y + r * s, z) for c, s in ring], [(0.5 + c / 2, 0.5 + s / 2) for c, s in ring],
              _material(name))
    o.visible_shadow = False


def _frame_box(scene, cam, points):
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    p = [world_to_camera_view(scene, cam, Vector(q)) for q in points]
    p = [v for v in p if v.z > 0]
    return (min(v.x for v in p), min(v.y for v in p), max(v.x for v in p), max(v.y for v in p)) if p else None


def add(scene, spec, objs, layer_of, cam, frame, catalogue, root, collection_of, parent_name):
    """[bpy] Place spec.people for the first view. Return (trace people, {category: {name: largest side m}})."""
    import bpy
    rows, sizes = [], {}
    if not spec.get("people"):
        return rows, {}
    bpy.context.view_layer.update()
    col = bpy.data.collections.new(parent_name)
    scene.collection.children.link(col)
    eye, target = frame["eye"], frame["target"]
    meshes = [o for o in objs if o.type == "MESH"]
    ground = _bvh(meshes)
    from mathutils import Vector
    doors = [_frame_box(scene, cam, [o.matrix_world @ Vector(c) for c in o.bound_box])
             for o in meshes if ENTRANCE.search(layer_of(o))]
    doors = entrance([d for d in doors if d], _frame_box(scene, cam, [target])[0])
    faults = []
    for i, p in enumerate(spec["people"]):
        spots = [p["at"]] if "at" in p else None
        if spots is None:
            a = p["along"]
            tree = _bvh([o for o in meshes if fnmatchcase(layer_of(o), a["layer"])])
            spots = along_points(lambda x, y: _down(tree, x, y, eye[2] + 1.5) is not None, eye, target,
                                 a["count"], a["spacing_m"], a["side"], a["offset_m"])
            if len(spots) < a["count"]:
                faults.append(f"people[{i}]: layer {a['layer']!r} has room for {len(spots)} of {a['count']}")
        for k, (x, y) in enumerate(spots):
            name = f"{parent_name}::person {i}.{k}"
            z = _down(ground, x, y, eye[2] + 1.5)  # from above head height, so a roof is not the floor
            if z is None:
                faults.append(f"people[{i}]: no surface under {x:.1f}, {y:.1f}")
                continue
            at, h = (x, y, z), p["height_m"]
            if p["kind"] == "cutout":
                width = _cutout(col, name, _png(p["asset"], root), at, h, eye)
            else:
                entry = catalogue.get(p["asset"]) if catalogue else None
                if entry is None:
                    raise ValueError(f"people: asset not in the library: {p['asset']}")
                asset, native, base = collection_of(entry)
                s = h / max(native, 0.1)
                e = bpy.data.objects.new(name, None)
                e.instance_type, e.instance_collection = "COLLECTION", asset
                e.location, e.scale = (x, y, z - base * s), (s, s, s)
                e.rotation_euler = (0, 0, turn(p.get("face", "camera"), at, eye))
                col.objects.link(e)
                width = h * 0.32
            if p["kind"] == "cutout":  # a 3D figure casts its own contact shadow
                _shadow(col, name + " shadow", at, width)
            r = width / 2
            box = _frame_box(scene, cam, [(x + dx, y + dy, z + dz) for dx in (-r, r) for dy in (-r, r) for dz in (0, h)])
            faults += placement_faults(f"people[{i}]", at, eye, box, doors)
            sizes[f"{i}.{k} {Path(p['asset']).stem}"] = round(max(h, width), 2)
            rows.append({"asset": p["asset"], "kind": p["kind"], "height": h, "license": p["license"],
                         "activity": p.get("activity"), "xy": [round(x, 2), round(y, 2)],
                         "at": [round(float(v), 2) for v in at]})
    if faults:
        raise ValueError("people faults:\n" + "\n".join(faults))
    return rows, {"person": sizes}
