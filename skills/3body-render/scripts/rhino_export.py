"""Export a Rhino model to glTF for the Blender backend, with each object named by its Rhino layer path (R2b).

Run inside Rhino (rhino-gh practice: your own slot, never the owner's window, never save over the source):
    import rhino_export; rhino_export.export(doc, r"<project>/model.3dm", r"<project>/model.glb")
Block instances are exploded so each piece keeps its own layer. Curves, points and clipping planes are left out.
Blender reads the layer path back from the object name (text before '|').
export() also writes <out stem>.probe.json (project.py); probe(doc, model, out) writes only the probe from a
doc that already holds the model (no glb, the doc is not changed)."""
import json
import math
from pathlib import Path

import Rhino  # noqa: E402

from backend_rhino import _import, _live_objects  # noqa: E402
import project as pj  # noqa: E402

RENDERABLE = (Rhino.DocObjects.ObjectType.Brep, Rhino.DocObjects.ObjectType.Extrusion,
              Rhino.DocObjects.ObjectType.Mesh, Rhino.DocObjects.ObjectType.SubD, Rhino.DocObjects.ObjectType.Surface)


def _explode_blocks(doc):
    for _ in range(8):  # nested blocks
        blocks = [o for o in doc.Objects.GetObjectList(Rhino.DocObjects.ObjectType.InstanceReference)]
        if not blocks:
            return
        for o in blocks:
            pieces, attrs, xforms = o.Explode(True)
            for g, a, x in zip(pieces, attrs, xforms):
                g = g.Geometry.Duplicate()  # Explode returns RhinoObjects of the definition
                g.Transform(x)
                doc.Objects.Add(g, a)
            doc.Objects.Delete(o, True)


def _boxes(doc, scale):
    """(layer path, box in metres) per renderable piece; block instances read as their exploded pieces."""
    def box(g, x=None):
        if x is not None:
            g = g.Duplicate()
            g.Transform(x)
        b = g.GetBoundingBox(True)
        return tuple(v * scale for v in (b.Min.X, b.Min.Y, b.Min.Z, b.Max.X, b.Max.Y, b.Max.Z))
    out = []
    for o in doc.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings()):
        if o.ObjectType in RENDERABLE:
            out.append((doc.Layers[o.Attributes.LayerIndex].FullPath, box(o.Geometry)))
        elif o.ObjectType == Rhino.DocObjects.ObjectType.InstanceReference:
            pieces, attrs, xforms = o.Explode(True)
            out += [(doc.Layers[a.LayerIndex].FullPath, box(g.Geometry, x))
                    for g, a, x in zip(pieces, attrs, xforms) if g.ObjectType in RENDERABLE]
    return out


def probe(doc, model, out):
    """Write <out stem>.probe.json from the doc: per layer boxes, units, up Z, north and location."""
    ea = doc.EarthAnchorPoint
    n = ea.ModelNorth
    loc = ({"lat": ea.EarthBasepointLatitude, "lon": ea.EarthBasepointLongitude,
            "elevation_m": ea.EarthBasepointElevation} if ea.EarthLocationIsSet() else None)
    scale = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Meters)
    p = pj.build_probe(_boxes(doc, scale), units=str(doc.ModelUnitSystem), up="Z",
                       north_deg=round(math.degrees(math.atan2(-n.X, n.Y)), 3), location=loc,
                       source=str(model), sha=pj.sha256(model))
    return pj.write_probe(out, p)


def export(doc, model, out):
    """Import model into the empty doc, prepare it, write out (.glb). Return a count summary."""
    if _live_objects(doc):
        raise RuntimeError("export needs an empty document in your own Rhino slot")
    _import(doc, model)
    _explode_blocks(doc)
    doc.Objects.UnselectAll()
    n = 0
    for o in doc.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings()):
        if o.ObjectType in RENDERABLE:
            o.Attributes.Name = f"{doc.Layers[o.Attributes.LayerIndex].FullPath}|{n}"
            o.CommitChanges()
            o.Select(True)
            n += 1
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    if not doc.ExportSelected(str(out)):
        raise RuntimeError(f"Rhino could not export {out}")
    return {"objects": n, "glb": str(out), "units": str(doc.ModelUnitSystem), "probe": str(probe(doc, model, out))}


def export_live(doc, out, plants=(), skip=()):
    """Copy the visible objects of an open doc into a headless doc and export that: the open doc is not changed.
    Layers that match a `plants` glob are not exported; their position and height go to <out stem>.plants.json
    (planting.py). Layers that match a `skip` glob are left out."""
    from fnmatch import fnmatchcase
    tmp = Rhino.RhinoDoc.CreateHeadless(None)
    tmp.ModelUnitSystem = doc.ModelUnitSystem
    scale = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Meters)
    index, placed, n = {}, [], [0]

    def layer_index(path):
        if path not in index:
            index[path] = tmp.Layers.FindByFullPath(path, -1)
            parent = None
            for part in path.split("::"):
                full = part if parent is None else f"{parent[0]}::{part}"
                i = tmp.Layers.FindByFullPath(full, -1)
                if i < 0:
                    layer = Rhino.DocObjects.Layer()
                    layer.Name = part
                    if parent:
                        layer.ParentLayerId = tmp.Layers[parent[1]].Id
                    i = tmp.Layers.Add(layer)
                parent = (full, i)
            index[path] = parent[1]
        return index[path]

    def add(g, path):
        a = Rhino.DocObjects.ObjectAttributes()
        a.LayerIndex, a.Name = layer_index(path), f"{path}|{n[0]}"
        tmp.Objects.Add(g, a)
        n[0] += 1

    try:
        for o in doc.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings()):
            layer = doc.Layers[o.Attributes.LayerIndex]
            path = layer.FullPath
            if not (o.Visible and layer.IsVisible) or any(fnmatchcase(path, g) for g in skip):
                continue
            if any(fnmatchcase(path, g) for g in plants):
                b = o.Geometry.GetBoundingBox(True)
                c = b.Center
                placed.append({"layer": path, "at": [c.X * scale, c.Y * scale, b.Min.Z * scale],
                               "height": (b.Max.Z - b.Min.Z) * scale})
            elif o.ObjectType == Rhino.DocObjects.ObjectType.InstanceReference:
                pieces, attrs, xforms = o.Explode(True)
                for g, a, x in zip(pieces, attrs, xforms):
                    if g.ObjectType in RENDERABLE:
                        g = g.Geometry.Duplicate()
                        g.Transform(x)
                        add(g, doc.Layers[a.LayerIndex].FullPath)
            elif o.ObjectType in RENDERABLE:
                add(o.Geometry.Duplicate(), path)
        for o in tmp.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings()):
            o.Select(True)
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        if not tmp.ExportSelected(str(out)):
            raise RuntimeError(f"Rhino could not export {out}")
    finally:
        tmp.Dispose()
    side = Path(out).with_suffix(".plants.json")
    side.write_text(json.dumps(placed), encoding="utf-8")
    return {"objects": n[0], "plants": len(placed), "glb": str(out), "placements": str(side)}
