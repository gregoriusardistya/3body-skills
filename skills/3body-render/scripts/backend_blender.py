"""Blender Cycles backend (R2b): render each view of a render_spec.json in the OPEN Blender interface.

Run through the bridge (blender_client.py render spec.json, or the MCP tool blender_render). Do not use -b:
the render window shows each sample. The model is the .glb from rhino_export.py; each object name starts
with its Rhino layer path, so the layer-to-material plan of render_core applies unchanged.
Each view writes <output.dir>/<view>.png and <view>.trace.json when its render is complete."""
import json
import math
import time
from pathlib import Path

import metrics  # noqa: E402
import planting  # noqa: E402
import render_core as rc  # noqa: E402
import render_spec as rs  # noqa: E402
import stages as sg  # noqa: E402
import asset_library as al  # noqa: E402
import blender_engine as be  # noqa: E402
import polyhaven as ph  # noqa: E402
import project as pj  # noqa: E402
import vegetation as vg  # noqa: E402

import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

SCENE = "3body-render"
SAMPLES = {"preview": 64, "final": 600}  # spec output.samples overrides


def _layer(obj):
    return obj.name.split("|")[0]


def _new_scene():
    old = bpy.data.scenes.get(SCENE)
    if old:
        bpy.data.scenes.remove(old)
    for col in [c for c in bpy.data.collections if c.name.startswith(rc.GENERATED)]:
        bpy.data.batch_remove(list(col.objects))  # one by one took minutes with thousands of plants
        bpy.data.collections.remove(col)
    scene = bpy.data.scenes.new(SCENE)
    bpy.context.window.scene = scene
    return scene


def _import(scene, model, sha):
    """Link the model collection. A glTF import takes about 60 s, so the collection stays in the file for reuse
    while the model bytes (sha256) are the same. Return (mesh objects, reused)."""
    key = be.import_key(model, sha)
    if be.reuse([c.name for c in bpy.data.collections], key):
        col = bpy.data.collections[key]
        scene.collection.children.link(col)
        return [o for o in col.all_objects if o.type == "MESH"], True
    col = bpy.data.collections.new(key)
    scene.collection.children.link(col)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[col.name]
    bpy.ops.import_scene.gltf(filepath=model)
    return [o for o in col.all_objects if o.type == "MESH"], False


def _probe(model, objs):
    """A model without a probe (a .glb not from rhino_export) gets one from the imported objects."""
    if pj.probe_path(model).is_file():
        return
    boxes = []
    for o in objs:
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        boxes.append((_layer(o), tuple(min(p[i] for p in pts) for i in range(3)) + tuple(max(p[i] for p in pts) for i in range(3))))
    pj.write_probe(model, pj.build_probe(boxes, units="Meters", up="Z", north_deg=None, location=None,
                                         source=str(model), sha=pj.sha256(model)))


def _ground(objs, layers):
    """BVH of the ground-layer meshes in world space, for dropping points and the eye onto the terrain."""
    verts, polys, dg = [], [], bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if not any(_layer(o) == k or _layer(o).startswith(k + "::") for k in layers):
            continue
        me = o.evaluated_get(dg).to_mesh()
        n = len(verts)
        verts += [o.matrix_world @ v.co for v in me.vertices]
        polys += [[n + i for i in p.vertices] for p in me.polygons]
        o.evaluated_get(dg).to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None


def _z(bvh, x, y):
    if bvh is None:
        return None
    hit = bvh.ray_cast(Vector((x, y, 10000)), Vector((0, 0, -1)))
    return None if hit[0] is None else hit[0].z


def _keep_out(objs, layers, margin=2.0):
    boxes = []
    for o in objs:
        if any(_layer(o) == k or _layer(o).startswith(k + "::") for k in layers):
            pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
            boxes.append([min(p.x for p in pts) - margin, min(p.y for p in pts) - margin,
                          max(p.x for p in pts) + margin, max(p.y for p in pts) + margin])
    return boxes


def _textured(m, maps, tile_m, tint_hex, tint_fac):
    """Poly Haven maps on a Principled BSDF. Box projection in world position: no UV map is needed."""
    n, links = m.node_tree.nodes, m.node_tree.links
    bsdf = n["Principled BSDF"]
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / tile_m,) * 3
    links.new(n.new("ShaderNodeNewGeometry").outputs["Position"], mp.inputs["Vector"])

    def tex(key, colour):
        t = n.new("ShaderNodeTexImage")
        img = maps[key]  # a library image (already in the file) or a Poly Haven file path
        t.image = img if isinstance(img, bpy.types.Image) else bpy.data.images.load(str(img), check_existing=True)
        t.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        t.projection, t.projection_blend = "BOX", 0.25
        links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t.outputs["Color"]
    tint = n.new("ShaderNodeMix")  # multiply the photo by the preset colour: keeps moss green, not bare brown
    tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
    tint.inputs["Factor"].default_value = maps.get("tint", tint_fac)  # a library role may set its own tint
    tint.inputs["B"].default_value = (*rc.hex_rgb(tint_hex), 1)
    links.new(tex("diff", True), tint.inputs["A"])
    links.new(tint.outputs["Result"], bsdf.inputs["Base Color"])
    if "rough" in maps:  # some library materials have no roughness or normal map
        links.new(tex("rough", False), bsdf.inputs["Roughness"])
    if "nor" in maps:
        nm = n.new("ShaderNodeNormalMap")
        links.new(tex("nor", False), nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])


def _material(name, pbr, cache, textures):
    if name in cache:
        return cache[name]
    m = bpy.data.materials.new(f"MAT_{name}")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"].inputs
    p["Base Color"].default_value = (*rc.hex_rgb(pbr["base_color"]), 1)
    p["Roughness"].default_value, p["Metallic"].default_value = pbr["roughness"], pbr.get("metallic", 0.0)
    if pbr.get("transmission"):
        p["Transmission Weight"].default_value, p["IOR"].default_value = pbr["transmission"], pbr.get("ior", 1.5)
    if name in textures:
        _textured(m, textures[name], pbr.get("tile_m", 3.0), pbr["base_color"], pbr.get("tint", 0.0))
    cache[name] = m
    return m


def _assign(objs, plan, cache, textures):
    names = {id(v): k for k, v in plan.items()}
    for o in objs:
        pbr = rc.material_for_layer(plan, _layer(o))
        if pbr is None:  # keep the imported material
            continue
        o.data.materials.clear()
        o.data.materials.append(_material(names[id(pbr)], pbr, cache, textures))


def _add_meshes(scene, meshes, plan, cache, textures):
    col = bpy.data.collections.new(rc.GENERATED)
    scene.collection.children.link(col)
    for layer, vs, fs in meshes:
        me = bpy.data.meshes.new(layer)
        me.from_pydata(vs, [], fs)
        o = bpy.data.objects.new(f"{layer}|x", me)
        col.objects.link(o)
        _assign([o], plan, cache, textures)


ASSETS = rc.GENERATED + " assets"  # starts with GENERATED, so _new_scene removes it with the other extras


def _lib_images(entry):
    """Append only the images of a library material .blend (packed maps come along in memory; the file is
    not written). Return {diff, rough, nor: Image}. Images appended before are reused by their asset id."""
    have = {i.get("asset_role"): i for i in bpy.data.images if i.get("asset_id") == entry["id"]}
    if {"diff", "rough", "nor"} <= set(have):
        return have
    with bpy.data.libraries.load(entry["blend_path"], link=False) as (src, dst):
        dst.images = list(al.image_roles(src.images).values())
    roles = al.image_roles([i.name for i in dst.images])
    out = {}
    for img in dst.images:
        role = next(r for r, n in roles.items() if n == img.name)
        img["asset_id"], img["asset_role"] = entry["id"], role
        out[role] = img
    return out


def _lib_collection(entry):
    """Link (not append) the asset collection of a library .blend; reuse a link made before. Return
    (collection, native height m, base z below the instance origin)."""
    path = str(Path(entry["blend_path"]).resolve())
    lib = next((lb for lb in bpy.data.libraries if str(Path(bpy.path.abspath(lb.filepath)).resolve()) == path), None)
    col = next((c for c in bpy.data.collections if lib and c.library == lib), None)
    if col is None:
        with bpy.data.libraries.load(entry["blend_path"], link=True) as (src, dst):
            names = list(src.collections)
            pick = next((n for n in names if n == entry["name"]), None) or next(
                (n for n in names if n not in ("Set", "Lighting", "Collection")), names[0])
            dst.collections = [pick]
        col = dst.collections[0]
    zs = [(o.matrix_world @ Vector(c)).z for o in col.all_objects if o.type == "MESH" for c in o.bound_box]
    lo, hi = (min(zs), max(zs)) if zs else (0.0, 1.0)
    return col, hi - lo, lo - col.instance_offset.z


def _place(scene, inst, used, data, target):
    """Collection instances of library trees and people on the scatter points. Return {id: count}."""
    import random
    col_out = bpy.data.collections.new(ASSETS)
    scene.collection.children.link(col_out)
    cache, count, variants = {}, {}, {}
    for it in inst:
        entry = used["people"] if it["kind"] == "person" else used["trees"][it["species"]]
        if entry["id"] not in cache:
            cache[entry["id"]] = _lib_collection(entry)
        col, native, base = cache[entry["id"]]
        rng = random.Random(it["seed"])
        if it["kind"] == "tree":
            s = rng.uniform(*data["trees"][it["species"]]["height_m"]) / max(native, 0.1)
            turn, sink = rng.uniform(0, 2 * math.pi), 0.15
        else:  # a realistic figure keeps its own size and looks toward the target (its front is -Y)
            s, sink = 1.0, 0.0
            turn = math.atan2(target[0] - it["at"][0], -(target[1] - it["at"][1]))
        x, y, z = it["at"]
        if it["kind"] == "tree":  # one variant of the asset set, not the whole set
            e = planting.instance(col, rng, (x, y, z - sink), s * native, turn, f"{ASSETS}::{entry['id']}", variants)
        else:
            e = bpy.data.objects.new(f"{ASSETS}::{entry['id']}", None)
            e.instance_type, e.instance_collection = "COLLECTION", col
            e.location, e.rotation_euler, e.scale = (x, y, z - base * s - sink), (0, 0, turn), (s, s, s)
        col_out.objects.link(e)
        count[entry["id"]] = count.get(entry["id"], 0) + 1
    return count


def _library(spec, sc):
    """Roles of this spec on the user's library (root: spec, env, user config). No root: all fall back.
    Returns (used, fallback, {source, root} for the trace)."""
    st = al.settings((spec.get("assets") or {}).get("library"))
    extras = spec.get("extras", [])
    species = (sc.get("trees") or {}).get("species", []) if "trees" in extras else []
    presets = list(spec["materials"].values()) + [p for k, p in (("path", "path-soil"), ("ground_smooth", "forest-floor"))
                                                  if k in sc]
    used, fallback = al.resolve(al.roles(), al.load(st["root"]), species=species, materials=presets, mood=spec["mood"],
                                people=bool(sc.get("people")) and "people" in extras, ids=st["ids"])
    return used, fallback, {"source": st["source"], "root": str(st["root"]) if st["root"] else None}


def _world(scene, mood, hdri=None):
    w = bpy.data.worlds.new("WLD_3body")
    w.use_nodes = True
    nodes, links = w.node_tree.nodes, w.node_tree.links
    bg = nodes["Background"]
    sky = mood.get("background", ["#e9edf2"])[0]
    bg.inputs["Color"].default_value = (*rc.hex_rgb(sky), 1)
    bg.inputs["Strength"].default_value = mood.get("sky_strength", 1.0)
    if hdri:
        env = nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        links.new(env.outputs["Color"], bg.inputs["Color"])
    scene.world = w


def _fog(scene, mood, centre):
    """Mist as a bounded box of scattering volume around the site. A world volume reaches to infinity;
    Cycles then rendered the whole frame black (measured), a bounded box does not."""
    if not mood.get("haze"):
        return
    me = bpy.data.meshes.new("FOG")
    me.from_pydata([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = bpy.data.objects.new("FOG", me)
    o.location, o.scale = centre, (600, 600, 160)
    o.visible_shadow = False
    scene.collection.objects.link(o)
    m = bpy.data.materials.new("MAT_fog")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (*rc.hex_rgb(mood.get("fog_color", "#e0e0e0")), 1)
    vol.inputs["Density"].default_value = mood["haze"] * 0.02
    vol.inputs["Anisotropy"].default_value = mood.get("haze_anisotropy", 0.0)  # > 0: light shafts toward the sun
    nt.links.new(vol.outputs["Volume"], nt.nodes.new("ShaderNodeOutputMaterial").inputs["Volume"])
    me.materials.append(m)


def _sun(scene, mood):
    s = mood.get("sun")
    if not s or s["elevation_deg"] <= 0:
        return
    el, az = math.radians(s["elevation_deg"]), math.radians(s["azimuth_deg"])
    to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    light = bpy.data.lights.new("LGT_Sun", "SUN")
    light.energy, light.angle = 4.0 * s["strength"], math.radians(1.5)
    light.color = rc.kelvin_rgb(s["kelvin"])
    o = bpy.data.objects.new("LGT_Sun", light)
    o.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)


def _camera(scene, view, frame, aspect, mood):
    cam = bpy.data.cameras.new(f"CAM_{view['name']}")
    cam.lens, cam.sensor_width, cam.sensor_fit, cam.clip_end = frame["lens_mm"], 36, "HORIZONTAL", 3000
    cam.shift_y = rc.shift_as_sensor_fraction(frame["shift_y"], aspect)
    eye, tgt = Vector(frame["eye"]), Vector(frame["target"])
    if mood.get("dof"):
        cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, (tgt - eye).length, 8
    o = bpy.data.objects.new(f"CAM_{view['name']}", cam)
    o.location, o.rotation_euler = eye, (tgt - eye).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)
    scene.camera = o
    return o


def _drift(scene, cam, frame):
    bpy.context.view_layer.update()  # a new camera object has an identity matrix until the layer updates
    x, y, z = frame["target"]
    a, b = (world_to_camera_view(scene, cam, Vector((x, y, z + dz))) for dz in (0, 10))
    return round(abs(a.x - b.x) * scene.render.resolution_x, 3)


def _device(scene):
    """Render on the GPU: first back end of rc.COMPUTE_ORDER with a device. Returns trace fields."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    types = [t[0] for t in prefs.get_device_types(bpy.context)]  # the enum items list is empty in Blender 5
    order = [t for t in rc.COMPUTE_ORDER if t in types]
    for kind in order:
        prefs.compute_device_type = kind
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == kind]  # the list also holds the same GPU under other back ends
        if gpus:
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            return {"device": "GPU", "compute_type": kind, "gpu_names": [d.name for d in gpus]}
    scene.cycles.device = "CPU"
    return {"device": "CPU", "compute_type": "NONE", "gpu_warning": f"no GPU device found for {types}"}


def _settings(scene, spec, mood):
    r = scene.render
    r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage = "CYCLES", *spec["output"]["size"], 100
    r.image_settings.file_format = "PNG"
    scene.cycles.samples = spec["output"].get("samples") or SAMPLES[spec["quality"]]
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform, scene.view_settings.exposure = "AgX", mood.get("exposure_ev", 0.0)


def run(spec_path):
    """Build the scene and start the first view. Next views start from the render_complete handler."""
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    bad = rs.check(spec)
    if bad:
        raise ValueError("render_spec faults:\n" + "\n".join(bad))
    data = rs.load_data(project=spec.get("project"))  # tune.py look fields live in project.data
    spec = rs.normalize(spec, data)
    if spec["engine"] != "blender":
        raise ValueError("backend_blender renders engine 'blender' only")
    spec["output"]["size"] = (spec["output"]["width"], spec["output"]["height"])
    clk, scene = sg.Stages(), _new_scene()
    clk.lap("clear_scene")
    sha = pj.sha256(spec["model"])  # once per round; project.sha256 keeps it while the file is unchanged
    clk.lap("hash")
    objs, reused = _import(scene, spec["model"], sha)
    clk.lap("import_glb")
    be.remember(objs)  # a reused import gets its own materials back
    _probe(spec["model"], objs)
    ctx = pj.resolve(spec["model"], spec)
    sc = spec.get("scene") or {}
    ground = _ground(objs, sc.get("ground_layers") or [n for n, r in ctx["roles"].items() if r == "context"])
    plan, cache, mood = rc.material_plan(spec, data), {}, rc.lights(spec, data)
    clk.lap("ground_bvh")
    assets = spec.get("assets") or {}
    res = assets.get("res", "2k")
    used, fallback, lib = _library(spec, sc)
    # the user's library first; Poly Haven only for the gaps
    fetched = {k: {**_lib_images(e), **({"tint": e["tint"]} if "tint" in e else {})}
               for k, e in used.get("materials", {}).items()}
    catalogue = al.load(al.settings(assets.get("library"))["root"])
    for k, v in (assets.get("textures") or {}).items():  # a library id first, else a Poly Haven id
        e = catalogue.get(v) if catalogue else None
        fetched[k] = _lib_images(e) if e else ph.ensure("texture", v, res)
    hdri = used["hdri"]["file_path"] if used.get("hdri") else (
        ph.ensure("hdri", assets["hdri"], res)["hdri"] if assets.get("hdri") else None)
    if catalogue and catalogue.get(assets.get("hdri")):  # a named library sky wins over the mood role
        hdri = catalogue.get(assets["hdri"])["file_path"]
    # the plan is keyed by layer; the spec names textures by material preset, so match on the preset's dict
    textures = {layer: fetched[p] for layer, pbr in plan.items() for p, m in data["materials"].items()
                if m is pbr and p in fetched}
    clk.lap("load_assets")
    _assign(objs, plan, cache, textures)
    style = be.style_context(objs, ctx["roles"], data, spec.get("purpose", "presentation"), _layer,
                             lambda pbr: _material("context-muted", pbr, cache, {}))
    clk.lap("materials")
    blocked = be.reframe(spec, ctx, data, be.bvh_clear(objs, ctx["roles"], ctx["subject_box"], _layer),
                         lambda x, y: _z(ground, x, y))
    clk.lap("reframe_bvh")
    keep = _keep_out(objs, (sc.get("trees") or {}).get("keep_clear", []))
    instanced = {"trees": set(used.get("trees", {})), "people": "people" in used} if used else None
    meshes, made = vg.build(sc, data, keep, lambda x, y: _z(ground, x, y), rc.GENERATED, instanced) if sc else ([], {})
    _add_meshes(scene, meshes, plan, cache, textures)
    placed = _place(scene, made.pop("instances", []), used, data, spec["views"][0]["camera"]["target"]) if used else {}
    clk.lap("vegetation")
    planted = planting.apply(scene, spec, catalogue, _lib_collection, ASSETS + " planting", clk.lap)
    library = {"asset_library": lib, "asset_roles": al.role_ids(used), "assets_used": al.licences(used),
               "asset_instances": {**placed, **planted}, "asset_fallback": fallback,
               "instances": sg.plant_count({**placed, **planted}, used.get("people", {}).get("id"))}
    _world(scene, mood, hdri)
    _fog(scene, mood, tuple(spec['views'][0]['camera']['target']))
    _sun(scene, mood)
    _settings(scene, spec, mood)
    device, trim, band = _device(scene), {}, data["framing"][spec.get("purpose", "presentation")]["luma_band"]
    out = Path(spec["output"]["dir"])
    out.mkdir(parents=True, exist_ok=True)
    queue = list(spec["views"])
    aspect = spec["output"]["width"] / spec["output"]["height"]

    def start():
        view = queue.pop(0)
        cam_spec = dict(view["camera"])
        if cam_spec.get("eye_height_m") is not None:
            z = _z(ground, *cam_spec["eye"][:2])
            if z is None:
                raise ValueError(f"view {view['name']!r}: no ground under the eye for eye_height_m")
            cam_spec["eye"] = [cam_spec["eye"][0], cam_spec["eye"][1], z + cam_spec["eye_height_m"]]
        frame = rc.camera_frame(cam_spec, aspect, view.get("vertical_correction", True))
        cam = _camera(scene, view, frame, aspect, mood)
        clk.lap("lights_camera")
        drift = _drift(scene, cam, frame)
        clk.lap("depsgraph_update")
        png = rc.output_path(spec, view["name"])  # a preview never writes over a final (LESSONS #259)
        scene.render.filepath = str(png)
        trace = rc.trace(spec, bpy.app.version_string, {"view": view["name"], "frame": frame, "light": mood,
                                                        "scene": made, "image": str(png), **device, **library,
                                                        "vertical_drift_px": drift,
                                                        "reused_import": reused, "context_style": style,
                                                        **blocked.get(view["name"], {}), "exposure_ev": scene.view_settings.exposure,
                                                        **{k: view[k] for k in ("exposure_trim",) if k in view}}, sha)
        clk.lap("trace")
        t0 = time.time()

        def unhook():
            clk.unwatch(bpy.app.handlers.render_stats)
            for hs in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):
                for h in [h for h in hs if h in (done, cancelled)]:
                    hs.remove(h)

        def cancelled(*_):  # a stopped render must not end silently: write the trace with cancelled true
            unhook()
            trace.update(cancelled=True, render_seconds=round(time.time() - t0, 1), image_exists=png.is_file())
            bpy.app.timers.register(lambda: png.with_name(png.stem + ".trace.json").write_text(
                json.dumps(trace, indent=1, default=str), encoding="utf-8") and None, first_interval=0.5)

        def done(*_):
            clk.render_end()
            r = scene.render
            trace.update(render_seconds=round(time.time() - t0, 1), samples=scene.cycles.samples,
                         width=r.resolution_x, height=r.resolution_y)
            trace["image_exists"] = png.is_file()
            # This handler runs on the render thread: bpy.data edits here crashed Blender (access violation).
            # Do the image check, the log and the next view on the main thread.
            bpy.app.timers.register(finish, first_interval=0.5)

        def finish():
            unhook()  # handler lists change on the main thread only
            clk.lap(None)  # the render time is render_seconds, not setup
            if spec["quality"] != "final" and be.exposure_trim(scene, png, view, trim, band):
                view["exposure_trim"]["first_render_s"] = trace["render_seconds"]
                queue.insert(0, view)  # the trace is written after the trimmed render only
                return start() and None
            check = be.check_png(png, trace)
            clk.lap("check")
            trace.update(timing={**clk.t, "render": trace["render_seconds"], "check": clk.stages["check"]}, stages=clk.stages, ram_mb=sg.peak_ram_mb())
            trace.update(check_ok=check["ok"], check_faults=check["faults"], **{k: check[k] for k in ("mean_luminance", "black_clip", "white_clip")})
            metrics.log_render(trace, trace["render_seconds"], check)
            png.with_name(png.stem + ".trace.json").write_text(json.dumps(trace, indent=1, default=str), encoding="utf-8")
            if queue:
                start()

        for hs in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):  # hooks of a stopped run
            for h in [h for h in hs if getattr(h, "__module__", "") == __name__]:
                hs.remove(h)
        bpy.app.handlers.render_complete.append(done)
        bpy.app.handlers.render_cancel.append(cancelled)
        if device["device"] == "GPU" and scene.cycles.device != "GPU":
            raise RuntimeError(f"GPU was selected but scene.cycles.device is {scene.cycles.device!r}")
        with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
            clk.render_begin(bpy.app.handlers.render_stats)
            bpy.ops.render.render("INVOKE_DEFAULT", write_still=True)
        return trace

    images = [str(rc.output_path(spec, v["name"])) for v in spec["views"]]  # before any view writes its file
    first = start()
    return {"views": len(spec["views"]), "images": images, "reused_import": reused, "scene": made, "first": first["image"], "drift_px": first["vertical_drift_px"]}
