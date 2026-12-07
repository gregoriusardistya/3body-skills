"""RAM: 16-bit plant maps use 16 bytes per pixel in Blender (4 bytes as 8-bit) and filled most of a render's
memory. Colour, normal, roughness and alpha maps look the same in 8 bits, so each one gets an 8-bit copy of the
same size in a user cache and the materials use that copy. Height and displacement maps keep 16 bits (bands),
and so do the HDRI sky and maps with values far outside 0..1. Plant maps (linked from an asset file) are also
limited to PLANT_PX: a leaf is some pixels wide in a picture. Surface maps of the model keep their size.
No library file changes."""
import hashlib
import os
import re
from pathlib import Path

PLANT_PX = 2048
SLACK = 0.05  # a normal map in .exr overshoots 1 a little; 8 bits clip that
KEEP = re.compile(r"(disp|height|bump)", re.I)


def cache_dir():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "3body" / "tex8"


def candidate(path, colorspace):
    """True when the file can go to 8 bits. An .exr holds linear values, so only a data map can go."""
    p = Path(path)
    if KEEP.search(p.stem):
        return False
    if p.suffix.lower() == ".png":
        return True
    return p.suffix.lower() == ".exr" and colorspace == "Non-Color"


def cache_name(path, stat, limit=0):
    key = f"{Path(path).resolve()}|{stat.st_mtime_ns}|{stat.st_size}|{limit}"
    return hashlib.sha1(key.encode()).hexdigest()[:20] + ".png"


def target_size(width, height, limit):
    """(width, height) with the longest side at most limit; limit 0: no limit."""
    k = min(1.0, limit / max(width, height)) if limit else 1.0
    return round(width * k), round(height * k)


def convert(src, out, limit=0):
    """[OpenImageIO, part of Blender] Write an 8-bit PNG copy. False: nothing to gain, or the values do not fit."""
    import OpenImageIO as oiio
    cfg = oiio.ImageSpec()
    cfg.attribute("oiio:UnassociatedAlpha", 1)  # keep the colour below a transparent pixel
    buf = oiio.ImageBuf(str(src), 0, 0, cfg)
    spec = buf.spec()
    size = target_size(spec.width, spec.height, limit)
    if spec.format.basetype == oiio.UINT8 and size == (spec.width, spec.height):
        return False
    if spec.format.basetype in (oiio.HALF, oiio.FLOAT):
        stats = oiio.ImageBufAlgo.computePixelStats(buf)
        if min(stats.min) < -SLACK or max(stats.max) > 1 + SLACK:
            return False
    if size != (spec.width, spec.height):
        buf = oiio.ImageBufAlgo.resize(buf, roi=oiio.ROI(0, size[0], 0, size[1], 0, 1, 0, spec.nchannels))
        buf.specmod().attribute("oiio:UnassociatedAlpha", 1)
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.stem + ".part.png")
    if not buf.write(str(part), "uint8"):
        raise OSError(f"textures: cannot write {part}: {buf.geterror()}")
    part.replace(out)
    return True


def _source(img):
    """[bpy] The file of an image; a packed image is written to the cache once."""
    import bpy
    path = Path(bpy.path.abspath(img.filepath, library=img.library))
    if not img.packed_file:
        return path if path.is_file() else None
    data = img.packed_file.data
    suffix = path.suffix.lower() or "." + img.file_format.lower()
    out = cache_dir() / "packed" / (hashlib.sha1(data).hexdigest()[:20] + suffix)
    if not out.is_file():
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    return out


def swap(trees, small):
    """Give each image node of the node trees its small copy. small: {image: copy}. Return the images that moved.
    ID.user_remap does not change linked materials, so a remap and a remove made each plant magenta."""
    moved = set()
    for tree in trees:
        for node in tree.nodes:
            image = getattr(node, "image", None)
            if image in small:
                node.image = small[image]
                moved.add(image)
    return moved


def shrink():
    """[bpy] Point the image nodes of each large map to its small copy. Return the number of maps. The large image
    stays in the file with no node, so Blender does not read its pixels."""
    import bpy
    trees = [m.node_tree for m in bpy.data.materials if m.node_tree] + list(bpy.data.node_groups)
    used = {i for t in trees for n in t.nodes if (i := getattr(n, "image", None))}
    small = {}
    for img in used:
        if img.source != "FILE":
            continue
        space = img.colorspace_settings.name
        limit = PLANT_PX if img.library else 0
        # img.size and img.is_float read all pixels; convert() decides from the file header instead
        if KEEP.search(Path(img.filepath or img.name).stem):
            continue
        path = _source(img)
        if path is None or not (candidate(path, space) or path.suffix.lower() in (".jpg", ".jpeg")):
            continue
        out = cache_dir() / cache_name(path, path.stat(), limit)
        refused = out.with_suffix(".skip")  # a map that cannot go to 8 bits is not read again
        if refused.is_file():
            continue
        if not out.is_file() and not convert(path, out, limit):
            refused.parent.mkdir(parents=True, exist_ok=True)
            refused.touch()
            continue
        copy = bpy.data.images.load(str(out), check_existing=True)
        copy.colorspace_settings.name = space
        copy.alpha_mode = img.alpha_mode
        small[img] = copy
    moved = swap(trees, small)
    for img in moved:
        img.buffers_free()
    return len(moved)
