"""Export a Rhino model to glTF for the Blender backend, with each object named by its Rhino layer path (R2b).

Run inside Rhino (rhino-gh practice: your own slot, never the owner's window, never save over the source):
    import rhino_export; rhino_export.export(doc, r"<project>/model.3dm", r"<project>/model.glb")
Block instances are exploded so each piece keeps its own layer. Curves, points and clipping planes are left out.
Blender reads the layer path back from the object name (text before '|').
export() also writes <out stem>.probe.json (project.py); probe(doc, model, out) writes only the probe from a
doc that already holds the model (no glb, the doc is not changed)."""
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
