"""Light story of a view: sky aligned with the sun, and warm light behind the openings.

Pure parts work without Blender; the parts marked [bpy] run inside Blender (backend_blender calls them).
All numbers come from the mood preset (data/moods.json: hdri_align, sky_fill, interior); no layer or asset id is here.

    hdri_rotation(u, azimuth_deg) -> Z turn of the sky mapping that puts its sun (image column u, 0..1)
        at the model azimuth (clockwise from +Y) of the sun lamp
    panels(verts, polys, centre, rule) -> [{at, face, size, area}] one light per vertical opening
"""
import math

import render_core as rc


def hdri_rotation(u, azimuth_deg):
    return ((0.5 - u) * 360 - (90 - azimuth_deg)) % 360


def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _islands(polys):
    """Polygon indices grouped by shared vertices (union-find)."""
    root = {}

    def find(v):
        while root.setdefault(v, v) != v:
            root[v] = root[root[v]]
            v = root[v]
        return v
    for p in polys:
        for v in p[1:]:
            root[find(v)] = find(p[0])
    out = {}
    for i, p in enumerate(polys):
        out.setdefault(find(p[0]), []).append(i)
    return list(out.values())


def _normal(pts):
    """Newell normal; its length is twice the polygon area."""
    n = [0.0, 0.0, 0.0]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        c = _cross(a, b)
        n = [n[i] + c[i] for i in range(3)]
    return n


def panels(verts, polys, centre, rule):
    """One panel per mesh island (a pane): it stands depth_m on the side of the building centre and faces out.
    Roof lights, floors and panes under min_area_m2 give no panel; the largest max_lights stay."""
    out = []
    for isl in _islands(polys):
        faces = [[list(verts[v]) for v in polys[i]] for i in isl]
        big = max(faces, key=lambda f: math.hypot(*_normal(f)))
        n = _normal(big)
        length = math.hypot(*n)
        if length < 1e-9 or math.hypot(n[0], n[1]) < 0.7 * length:
            continue
        flat = math.hypot(n[0], n[1])
        out_n = [n[0] / flat, n[1] / flat, 0.0]
        side = [-out_n[1], out_n[0], 0.0]
        pts = [p for f in faces for p in f]
        lo_hi = [(min(vals), max(vals)) for vals in ([_dot(p, a) for p in pts] for a in (out_n, side, (0, 0, 1)))]
        mid = [(a + b) / 2 for a, b in lo_hi]
        c = [out_n[i] * mid[0] + side[i] * mid[1] + (0, 0, 1)[i] * mid[2] for i in range(3)]
        if _dot(_sub(c, centre), out_n) < 0:
            out_n = [-v for v in out_n]
        size = (lo_hi[1][1] - lo_hi[1][0], lo_hi[2][1] - lo_hi[2][0])
        area = size[0] * size[1]
        if area < rule["min_area_m2"]:
            continue
        out.append({"at": tuple(c[i] - out_n[i] * rule["depth_m"] for i in range(3)),
                    "face": tuple(out_n), "size": size, "area": area})
    return sorted(out, key=lambda p: -p["area"])[:rule["max_lights"]]


def sky_fill(tree, background, mood):
    """Light surfaces with mood sky_fill while the camera still sees sky_strength: a backlit facade stays
    readable and the clouds do not clip. The sun lamp does not change."""
    fill = mood.get("sky_fill")
    if fill is None:
        return None
    path, pick = tree.nodes.new("ShaderNodeLightPath"), tree.nodes.new("ShaderNodeMapRange")
    pick.inputs["To Min"].default_value, pick.inputs["To Max"].default_value = fill, mood.get("sky_strength", 1.0)
    tree.links.new(path.outputs["Is Camera Ray"], pick.inputs[0])
    tree.links.new(pick.outputs["Result"], background.inputs["Strength"])
    return fill


# ---- [bpy] parts ----

def aim_sky(world, env, mood):
    """[bpy] Turn the environment texture so the brightest column above its horizon meets the sun lamp."""
    import numpy as np
    sun = mood.get("sun")
    if not mood.get("hdri_align") or not sun:
        return None
    w, h = env.image.size
    px = np.empty(w * h * 4, np.float32)
    env.image.pixels.foreach_get(px)
    sky = px.reshape(h, w, 4)[h // 2:, :, :3] @ np.array((0.2126, 0.7152, 0.0722), np.float32)  # rows run bottom-up
    top = np.sort(sky, axis=0)[-max(1, h // 40):].mean(axis=0)  # a bright band, not one hot pixel
    k = max(1, w // 72)
    smooth = np.convolve(np.concatenate((top[-k:], top, top[:k])), np.ones(2 * k + 1), "valid")
    turn = hdri_rotation((int(smooth.argmax()) + 0.5) / w, sun["azimuth_deg"])
    nt = world.node_tree
    coord, mapping = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(turn)
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    return round(turn, 1)


def interior(scene, objs, mood, plan, materials, centre, layer):
    """[bpy] Area lights behind the objects whose material preset is in mood.interior.presets."""
    import bpy
    from mathutils import Vector
    rule = mood.get("interior")
    if not rule or centre is None:
        return 0
    glass = [materials[p] for p in rule["presets"] if p in materials]
    verts, polys = [], []
    for o in objs:
        if o.hide_render or not any(rc.material_for_layer(plan, layer(o)) is m for m in glass):
            continue
        n, seen = len(verts), {}
        for p in o.data.polygons:
            ids = []
            for v in p.vertices:  # glTF splits vertices per face: weld by position so a pane is one island
                co = o.matrix_world @ o.data.vertices[v].co
                key = tuple(round(c, 3) for c in co)
                if key not in seen:
                    seen[key] = len(verts)
                    verts.append(tuple(co))
                ids.append(seen[key])
            polys.append(ids)
    found = panels(verts, polys, centre, rule)
    for i, p in enumerate(found):
        lamp = bpy.data.lights.new(f"LGT_Interior_{i}", "AREA")
        lamp.shape, (lamp.size, lamp.size_y) = "RECTANGLE", [max(0.1, s * 0.9) for s in p["size"]]
        lamp.energy, lamp.color = rule["w_per_m2"] * p["area"], rc.kelvin_rgb(rule["kelvin"])
        o = bpy.data.objects.new(lamp.name, lamp)
        o.location, o.rotation_euler = p["at"], Vector(p["face"]).to_track_quat("-Z", "Y").to_euler()
        o.visible_camera = False
        scene.collection.objects.link(o)
    return len(found)
