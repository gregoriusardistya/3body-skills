"""output.passes: compositing files beside a finished render, <stem>.<pass>.png|exr.

beauty is a copy of the render. alpha, depth and mist come from one short second render with a transparent
film and no fog volume, so the beauty picture does not change. alpha: 16-bit PNG. depth: float EXR in metres.
mist: 16-bit PNG, 0 at the camera and 1 at 1.5 times the distance to the camera target."""
import shutil
from pathlib import Path

FILES = {"beauty": "png", "alpha": "png", "depth": "exr", "mist": "png"}
CHANNEL = {"alpha": ".Combined.A", "depth": ".Depth.Z", "mist": ".Mist.Z"}
SAMPLES = 16


def check(wanted):
    if wanted is None:
        return []
    if not isinstance(wanted, list) or set(wanted) - set(FILES):
        return [f"output.passes must list only {', '.join(FILES)}"]
    return []


def names(png, wanted):
    png = Path(png)
    return {p: png.with_name(f"{png.stem}.{p}.{FILES[p]}") for p in wanted}


def channel(channels, name):
    return next(i for i, c in enumerate(channels) if c.endswith(CHANNEL[name]))


def _split(exr, files):
    import numpy as np
    import OpenImageIO as oiio
    src = oiio.ImageInput.open(str(exr))
    names_, planes, k = [], [], 0
    while src.seek_subimage(k, 0):
        names_ += list(src.spec().channelnames)
        px = src.read_image(k, 0, 0, src.spec().nchannels, "float")
        planes += [px[:, :, i] for i in range(px.shape[2])]
        k += 1
    src.close()
    for name, path in files.items():
        a = np.ascontiguousarray(planes[channel(names_, name)][:, :, None])
        out = oiio.ImageOutput.create(str(path))
        out.open(str(path), oiio.ImageSpec(a.shape[1], a.shape[0], 1, "float" if path.suffix == ".exr" else "uint16"))
        out.write_image(a if path.suffix == ".exr" else np.clip(a, 0, 1))
        out.close()


def render(scene, png, wanted, distance_m, hide=()):
    """[bpy] Write the wanted passes of the current camera. Return {pass: path} for the trace."""
    import bpy
    files = names(png, wanted)
    if "beauty" in files:
        shutil.copyfile(png, files["beauty"])
    data = {p: f for p, f in files.items() if p != "beauty"}
    if data:
        r, v, fmt = scene.render, scene.view_layers[0], scene.render.image_settings
        old = (r.filepath, r.film_transparent, scene.cycles.samples, scene.cycles.use_denoising, fmt.media_type)
        hidden = [o for o in hide if o and not o.hide_render]
        exr = Path(png).with_name(Path(png).stem + ".layers.exr")
        try:
            for o in hidden:
                o.hide_render = True
            v.use_pass_z = v.use_pass_mist = True
            mist = scene.world.mist_settings
            mist.start, mist.depth, mist.falloff = 0.0, 1.5 * distance_m, "LINEAR"
            r.filepath, r.film_transparent = str(exr), True
            scene.cycles.samples, scene.cycles.use_denoising = SAMPLES, False
            fmt.media_type = "MULTI_LAYER_IMAGE"
            fmt.file_format = "OPEN_EXR_MULTILAYER"
            with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
                bpy.ops.render.render(write_still=True)
            _split(exr, data)
        finally:
            for o in hidden:
                o.hide_render = False
            r.filepath, r.film_transparent, scene.cycles.samples, scene.cycles.use_denoising = old[:4]
            fmt.media_type = old[4]
            fmt.file_format = "PNG"
            exr.unlink(missing_ok=True)
    return {p: str(f) for p, f in files.items()}
