"""3BODY section drawing out of Rhino: named cut and section styles.

In Rhino (mcp run_python, after docstd.doc_setup; one call per step):
    dk.cut_setup(doc, "detail-a", {"origin": [0, 5, 3], "normal": [0, -1, 0], "size": [8, 6], "depth": 2})
    dk.section_styles(doc, {"Walls": {"pattern": "CONC", "pat": "beton.pat", "scale": 0.2}})
normal points to the viewer; size and depth are model units. Patterns come from the .pat files under
spec assets.root; the root "builtin" is the user's choice of Rhino's own patterns.
"""
import math
from pathlib import Path

import docstd

PLUGIN = Path(__file__).resolve().parents[3]
ASK_ROOT = ('spec assets.root is missing. Which folder holds your hatch .pat files and templates? '
            '(or "builtin" to use Rhino\'s own patterns)')


class RhinoDraw(docstd.RhinoPort):
    """The only drawkit code that touches RhinoCommon."""
    def put_clipping_plane(self, name, cut, layer):
        import System
        from System.Collections.Generic import List
        g, table = self.rh.Geometry, self.doc.Objects
        for old in list(table.FindByLayer(self._layer(layer)) or []):
            if old.Attributes.Name == name:
                table.Delete(old, True)
        o, x, y, n = self._frame(cut)
        w, h = cut["size"]
        att = self.rh.DocObjects.ObjectAttributes()
        att.Name, att.LayerIndex = name, self._layer(layer).Index
        # Rhino keeps the arrow side of a clipping plane, so the arrow points away from the viewer.
        plane = g.Plane(o - x * (w / 2) + y * (h / 2), x, -y)
        nobody = List[System.Guid]([System.Guid.NewGuid()])     # clips no viewport until the user picks one
        if table.AddClippingPlane(plane, w, h, nobody, att) == System.Guid.Empty:
            raise RuntimeError(f"Rhino refused clipping plane {name}")

    def _frame(self, cut):
        g = self.rh.Geometry
        o, n = g.Point3d(*cut["origin"]), g.Vector3d(*cut["normal"])
        n.Unitize()
        up = g.Vector3d.YAxis if abs(n.Z) > 0.999 else g.Vector3d.ZAxis
        x = g.Vector3d.CrossProduct(up, n)
        x.Unitize()
        return o, x, g.Vector3d.CrossProduct(n, x), n

    def hatch_index(self, pattern, pat):
        kind, table = self.rh.DocObjects.HatchPattern, self.doc.HatchPatterns
        if pat is None:
            name, found = pattern, getattr(kind.Defaults, pattern, None)
        else:
            name = f"{pattern} [{Path(pat).stem}]"              # never shadowed by a same-named pattern
            found = next((p for p in kind.ReadFromFile(pat, True) or [] if p.Name.lower() == pattern.lower()), None)
        if found is None:
            raise ValueError(f"no hatch pattern {pattern!r} in {pat or 'Rhino defaults'}")
        for p in table:
            if p.Name == name and not p.IsDeleted:
                return p.Index
        found.Name = name
        return table.Add(found)

    def set_section_style(self, layer, style):
        target = self._layer(layer)
        if target is None:
            raise ValueError(f"no layer {layer}")
        section = self.rh.DocObjects.SectionStyle()
        section.HatchIndex, section.HatchScale = style["hatch"], style["scale"]
        section.HatchRotationRadians = math.radians(style["rotation"])
        section.BoundaryVisible, section.BoundaryWidthScale = True, style["boundary"]
        target.SetCustomSectionStyle(section)

def _port(doc):
    return doc if hasattr(doc, "put_clipping_plane") else RhinoDraw(doc)


def _spec(port):
    spec = docstd.load_spec(port)
    if spec is None:
        raise ValueError("the document has no spec; run docstd.doc_setup first")
    return spec


def cut_setup(doc, name, plane):
    """Add (or move) the named clipping plane on 3BODY::CUT and record it in spec["cuts"]."""
    port = _port(doc)
    spec = _spec(port)
    if not name.strip() or "::" in name:
        raise ValueError('a cut name must be non-empty and without "::"')
    if not any(plane["normal"]) or min(*plane["size"], plane["depth"]) <= 0:
        raise ValueError("a cut needs a non-zero normal and a positive size and depth")
    port.put_clipping_plane(name, plane, docstd.ROOT + "::CUT")
    spec.setdefault("cuts", {})[name] = plane
    docstd.store_spec(port, spec)


def _pattern_file(assets, entry):
    if str(assets["root"]) == "builtin":
        return None
    root = Path(assets["root"]).resolve()
    listed = assets.get("pat", [])
    pat = entry.get("pat")
    if pat not in listed:
        raise ValueError(f'each style needs a "pat" listed in spec assets.pat {listed}; got {pat!r}')
    path = (root / pat).resolve()
    if not path.is_file() or path.is_relative_to(PLUGIN):
        raise ValueError(f"pat file {path} is not a user file (missing, or bundled with the plugin)")
    return str(path)


def section_styles(doc, mapping):
    """mapping: {material layer: {"pattern", "pat", "scale", "rotation" (deg), "boundary" (width factor)}}."""
    port = _port(doc)
    spec = _spec(port)
    if not str(spec["assets"].get("root") or "").strip():
        raise ValueError(ASK_ROOT)
    files = {layer: _pattern_file(spec["assets"], e) for layer, e in mapping.items()}   # all valid first
    for layer, e in mapping.items():
        port.set_section_style(layer, {"hatch": port.hatch_index(e["pattern"], files[layer]),
                                       "scale": e.get("scale", 1.0), "rotation": e.get("rotation", 0.0),
                                       "boundary": e.get("boundary", 2.0)})
    spec.setdefault("section_styles", {}).update(mapping)
    docstd.store_spec(port, spec)
