"""Export a Rhino model to glTF for the Blender backend, with each object named by its Rhino layer path (R2b).

Run inside Rhino (rhino-gh practice: your own slot, never the owner's window, never save over the source):
    import rhino_export; rhino_export.export(doc, r"C:/.../model.3dm", r"C:/.../model.glb")
Block instances are exploded so each piece keeps its own layer. Curves, points and clipping planes are left out.
Blender reads the layer path back from the object name (text before '|')."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import Rhino  # noqa: E402

from backend_rhino import _import, _live_objects  # noqa: E402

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
    return {"objects": n, "glb": str(out), "units": str(doc.ModelUnitSystem)}
