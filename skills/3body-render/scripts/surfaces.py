"""Materials of the Blender backend: library images, textured Principled materials and their assignment."""
import asset_library as al  # noqa: E402
import render_core as rc  # noqa: E402

import bpy  # noqa: E402

try:
    from mathutils import Vector  # noqa: E402
except ImportError:  # tests run without Blender
    Vector = None


def _layer(obj):
    return obj.name.split("|")[0]


DICE = "3body_dice"  # adaptive subdivision of the meshes that take true displacement


def _math(n, links, op, a, b):
    x = n.new("ShaderNodeMath")
    x.operation = op
    for i, v in enumerate((a, b)):
        if isinstance(v, (int, float)):
            x.inputs[i].default_value = v
        else:
            links.new(v, x.inputs[i])
    return x.outputs["Value"]


def _mix(n, links, kind, fac, a, b):
    """RGBA mix of a and b (sockets or hex colours) by fac (socket or number)."""
    x = n.new("ShaderNodeMix")
    x.data_type, x.blend_type = "RGBA", kind
    for key, v in (("Factor", fac), ("A", a), ("B", b)):
        if isinstance(v, str):
            x.inputs[key].default_value = (*rc.hex_rgb(v), 1)
        elif isinstance(v, (int, float)):
            x.inputs[key].default_value = v
        else:
            links.new(v, x.inputs[key])
    return x.outputs["Result"]


def _noise(n, links, position, size_m, lo, hi):
    """World noise with features of size_m, stretched to lo..hi."""
    t = n.new("ShaderNodeTexNoise")
    t.inputs["Scale"].default_value = 1 / size_m
    t.inputs["Detail"].default_value = 3.0
    links.new(position, t.inputs["Vector"])
    r = n.new("ShaderNodeMapRange")  # noise stays near 0.5: use 0.35..0.65 for the full range
    for key, v in (("From Min", 0.35), ("From Max", 0.65), ("To Min", lo), ("To Max", hi)):
        r.inputs[key].default_value = v
    links.new(t.outputs[0], r.inputs["Value"])
    return r.outputs["Result"]


def textured(m, maps, pbr):
    """PBR maps on a Principled BSDF. Box projection in world position: no UV map is needed, and tile_m is the
    real size of one tile in metres. Preset data: relief_m (depth of the height map), displace (true
    displacement, else bump), macro {scale_m, value, rough, mix},
    wear {strength, distance_m, blotch_m, color} and grain {size_m, height_m}."""
    n, links = m.node_tree.nodes, m.node_tree.links
    bsdf = n["Principled BSDF"]
    position = n.new("ShaderNodeNewGeometry").outputs["Position"]

    def mapping(scale, turn=0.0):
        mp = n.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale,) * 3
        mp.inputs["Rotation"].default_value = (0, 0, turn)
        links.new(position, mp.inputs["Vector"])
        return mp.outputs["Vector"]
    base = mapping(1 / pbr.get("tile_m", 3.0))

    def tex(key, colour, vector=base):
        t = n.new("ShaderNodeTexImage")
        img = maps[key]  # a library image (already in the file) or a Poly Haven file path
        t.image = img if isinstance(img, bpy.types.Image) else bpy.data.images.load(str(img), check_existing=True)
        t.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        t.projection, t.projection_blend = "BOX", 0.25
        links.new(vector, t.inputs["Vector"])
        return t.outputs["Color"]

    macro, wear = pbr.get("macro"), pbr.get("wear")
    colour = tex("diff", True)
    if macro:  # a second, turned and larger copy of the photo in patches breaks the repeat
        patch = _noise(n, links, position, macro["scale_m"] * 0.45, 0.0, macro.get("mix", 0.5))
        colour = _mix(n, links, "MIX", patch, colour, tex("diff", True, mapping(0.43 / pbr.get("tile_m", 3.0), 0.65)))
    # multiply the photo by the preset colour: keeps moss green, not bare brown
    colour = _mix(n, links, "MULTIPLY", maps.get("tint", pbr.get("tint", 0.0)), colour, pbr["base_color"])
    rough = tex("rough", False) if "rough" in maps else None  # some library materials have no roughness map
    if macro:
        v = macro.get("value", 0.2)
        shade = _math(n, links, "MULTIPLY", _noise(n, links, position, macro["scale_m"], 1 - v, 1 + v),
                      _noise(n, links, position, macro["scale_m"] / 5, 1 - v / 2, 1 + v / 2))
        colour = _mix(n, links, "MULTIPLY", 1.0, colour, shade)
        r = macro.get("rough", 0.1)
        rough = _math(n, links, "ADD", rough or pbr["roughness"], _noise(n, links, position, macro["scale_m"] / 2, -r, r))
    if wear:  # dirt where surfaces meet (ambient occlusion) and in loose blotches
        ao = n.new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = wear.get("distance_m", 0.5)
        ao.samples, ao.only_local = 4, True  # without only_local the plants around soil a whole bed
        edge = _math(n, links, "SUBTRACT", 1.0, ao.outputs["AO"])
        blot = _noise(n, links, position, wear.get("blotch_m", 1.5), -0.6, 0.6)
        dirt = _math(n, links, "MULTIPLY", _math(n, links, "ADD", edge, _math(n, links, "MAXIMUM", blot, 0.0)),
                     wear["strength"])
        dirt = _math(n, links, "MINIMUM", dirt, 1.0)
        colour = _mix(n, links, "MIX", dirt, colour, wear.get("color", "#3a332a"))
    links.new(colour, bsdf.inputs["Base Color"])
    if rough:
        links.new(rough, bsdf.inputs["Roughness"])
    normal = None
    if "nor" in maps:
        nm = n.new("ShaderNodeNormalMap")
        links.new(tex("nor", False), nm.inputs["Color"])
        normal = nm.outputs["Normal"]
    relief = pbr.get("relief_m", 0.0) if "disp" in maps else 0.0
    if relief and pbr.get("displace"):
        d = n.new("ShaderNodeDisplacement")
        d.inputs["Scale"].default_value, d.inputs["Midlevel"].default_value = relief, 0.5
        links.new(tex("disp", False), d.inputs["Height"])
        links.new(d.outputs["Displacement"], n["Material Output"].inputs["Displacement"])
        m.displacement_method = "BOTH"  # detail below the dicing size stays as bump
    elif relief:
        bump = n.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1.0, relief
        links.new(tex("disp", False), bump.inputs["Height"])
        if normal:
            links.new(normal, bump.inputs["Normal"])
        normal = bump.outputs["Normal"]
    grain = pbr.get("grain")
    if grain:  # aggregate finer than the photo can show
        g = n.new("ShaderNodeBump")
        g.inputs["Strength"].default_value, g.inputs["Distance"].default_value = 1.0, grain["height_m"]
        links.new(_noise(n, links, position, grain["size_m"], 0.0, 1.0), g.inputs["Height"])
        if normal:
            links.new(normal, g.inputs["Normal"])
        normal = g.outputs["Normal"]
    if normal:
        links.new(normal, bsdf.inputs["Normal"])


def dice(objs, eye, cfg, world=lambda o, p: o.matrix_world @ Vector(p)):
    """Give adaptive subdivision to the meshes with true displacement within cfg near_m of the eye; take it
    away from all others (a reused import keeps modifiers). A mesh over cfg max_area_m2 keeps bump only: its long
    edges dice into more memory than the machine has. Return the number of meshes."""
    count = 0
    for o in objs:
        old = o.modifiers.get(DICE)
        if old:
            o.modifiers.remove(old)
        if not any(x and x.get("displace_m") for x in o.data.materials) or sum(p.area for p in o.data.polygons) > cfg["max_area_m2"]:
            continue
        pts = [world(o, c) for c in o.bound_box]
        gap = [max(min(p[i] for p in pts) - eye[i], 0, eye[i] - max(p[i] for p in pts)) for i in range(3)]
        if sum(g * g for g in gap) ** 0.5 > cfg["near_m"]:
            continue
        mod = o.modifiers.new(DICE, "SUBSURF")
        mod.subdivision_type, mod.levels = "SIMPLE", 0  # SIMPLE keeps the shape; no viewport cost
        mod.use_adaptive_subdivision, mod.adaptive_space, mod.adaptive_pixel_size = True, "PIXEL", cfg["pixel_px"]
        count += 1
    return count


def material(name, pbr, cache, textures, preset=None):
    if name in cache:
        return cache[name]
    m = bpy.data.materials.new(f"MAT_{name}")
    if hasattr(m, "__setitem__"):
        m["3body_preset"] = preset or name
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"].inputs
    p["Base Color"].default_value = (*rc.hex_rgb(pbr["base_color"]), 1)
    p["Roughness"].default_value, p["Metallic"].default_value = pbr["roughness"], pbr.get("metallic", 0.0)
    if "specular" in pbr:
        for spec_key in ("Specular IOR Level", "Specular"):
            if spec_key in p:
                p[spec_key].default_value = pbr["specular"]
                break
    if pbr.get("transmission"):
        p["Transmission Weight"].default_value, p["IOR"].default_value = pbr["transmission"], pbr.get("ior", 1.5)
    if name in textures:
        textured(m, textures[name], pbr)
        if pbr.get("displace") and "disp" in textures[name]:
            m["displace_m"] = pbr.get("relief_m", 0.0)
    cache[name] = m
    return m


def assign(objs, plan, cache, textures, presets=None):
    names = {id(v): k for k, v in plan.items()}
    for o in objs:
        pbr = rc.material_for_layer(plan, _layer(o))
        if pbr is None:  # keep the imported material
            continue
        preset = (presets or {}).get(id(pbr))
        o.data.materials.clear()
        o.data.materials.append(material(names[id(pbr)], pbr, cache, textures, preset=preset))


def lib_images(entry):
    """Append only the images of a library material .blend (packed maps come along in memory; the file is
    not written). Return {diff, rough, nor, disp: Image}. Images appended before are reused by their asset id."""
    have = {i.get("asset_role"): i for i in bpy.data.images if i.get("asset_id") == entry["id"]}
    with bpy.data.libraries.load(entry["blend_path"], link=False) as (src, dst):
        wanted = al.image_roles(src.images)
        dst.images = [] if set(wanted) <= set(have) else list(wanted.values())
    if not dst.images:
        return have
    roles = al.image_roles([i.name for i in dst.images])
    out = {}
    for img in dst.images:
        role = next(r for r, n in roles.items() if n == img.name)
        img["asset_id"], img["asset_role"] = entry["id"], role
        out[role] = img
    return out
