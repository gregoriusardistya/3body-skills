"""Site backdrop from a 360 degree equirectangular photo (spec site.plate {path, rotation_deg?, strength?}).

Only camera rays see the plate: the light stays from the mood sky and the sun lamp. The photo sky is cut
away so the mood sky stays, and the land gets a warm grade with haze toward the horizon.
rotation_deg is the compass bearing (from true north, clockwise) of the centre column of the image.

    rgba(rgb) -> rgba      [pure] rows top-down, 0..1
    turn_deg(cfg, north_deg) -> Z turn of the sky mapping
    add(world, cfg, north_deg, exposure_ev) -> trace dict      [bpy]
"""
import math

import numpy as np

import light

WARM, HAZE, HAZE_MAX, HAZE_DEG = (1.10, 0.97, 0.76), (0.80, 0.66, 0.50), 0.55, 9.0
SKY_BLUE, SKY_LUMA, SEARCH_DEG, FLOOR_DEG = 0.16, 0.62, 20.0, 0.5
LUMA = np.array((0.2126, 0.7152, 0.0722), np.float32)


def rgba(rgb, warm=WARM, haze_color=HAZE, haze_max=HAZE_MAX, haze_deg=HAZE_DEG):
    a = np.asarray(rgb, np.float32)[..., :3]
    h = a.shape[0]
    elevation = 90 - (np.arange(h) + 0.5) * 180 / h
    # land = not blue and not bright; below the first land pixel of a column all is land
    land = (a[..., 2] - a[..., 0] < SKY_BLUE) & (a @ LUMA < SKY_LUMA)
    land[elevation > SEARCH_DEG] = False
    land[elevation < FLOOR_DEG] = True
    alpha = np.maximum.accumulate(land, axis=0).astype(np.float32)
    haze = (haze_max * np.exp(-np.abs(elevation) / haze_deg)).astype(np.float32)[:, None, None]
    col = np.clip(a * np.float32(warm), 0, 1)
    col = col + haze * (np.float32(haze_color) - col)
    return np.dstack((col, alpha))


def turn_deg(cfg, north_deg):
    return light.hdri_rotation(0.5, cfg.get("rotation_deg", 0) - north_deg)


def add(world, cfg, north_deg, exposure_ev):
    """[bpy] Mix a second background over the world for camera rays where the plate is land."""
    import bpy
    src = bpy.data.images.load(cfg["path"], check_existing=False)
    w, h = src.size
    px = np.empty(w * h * 4, np.float32)
    src.pixels.foreach_get(px)
    bpy.data.images.remove(src)
    out = rgba(px.reshape(h, w, 4)[::-1],
               warm=tuple(cfg.get("warm", WARM)),
               haze_color=tuple(cfg.get("haze", HAZE)),
               haze_max=float(cfg.get("haze_max", HAZE_MAX)),
               haze_deg=float(cfg.get("haze_deg", HAZE_DEG)))  # Blender rows run bottom-up
    out[..., :3] *= out[..., 3:]  # no photo sky may bleed over the cut edge
    out[..., :3] += (1 - out[..., 3:]) * np.float32(tuple(cfg.get("haze", HAZE)))
    solid = out.copy()
    solid[..., 3] = 1
    nt = world.node_tree
    new = nt.nodes.new
    turn = turn_deg(cfg, north_deg)
    coord, mapping = new("ShaderNodeTexCoord"), new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(turn)
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    # an environment node has no alpha output: the land mask goes in a second image
    nodes = []
    for name, data in (("colour", solid), ("mask", np.dstack([out[..., 3]] * 3 + [np.ones((h, w))]))):
        img = bpy.data.images.new(f"IMG_3body_plate_{name}", w, h, alpha=True)
        img.pixels.foreach_set(np.ascontiguousarray(data[::-1], np.float32).ravel())
        img.pack()
        env = new("ShaderNodeTexEnvironment")
        env.image = img
        nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
        nodes.append(env)
    env, mask = nodes
    back, mix, path, both = new("ShaderNodeBackground"), new("ShaderNodeMixShader"), new("ShaderNodeLightPath"), new("ShaderNodeMath")
    # undo the camera exposure so strength 1.0 shows the photo at its own brightness
    back.inputs["Strength"].default_value = cfg.get("strength", 1.0) * 2 ** -exposure_ev
    nt.links.new(env.outputs["Color"], back.inputs["Color"])
    both.operation = "MULTIPLY"
    nt.links.new(path.outputs["Is Camera Ray"], both.inputs[0])
    nt.links.new(mask.outputs["Color"], both.inputs[1])
    output = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    nt.links.new(both.outputs[0], mix.inputs[0])
    nt.links.new(nt.nodes["Background"].outputs[0], mix.inputs[1])
    nt.links.new(back.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], output.inputs["Surface"])
    return {"path": cfg["path"], "turn_deg": round(turn, 1), "px_per_deg": round(w / 360, 2)}
