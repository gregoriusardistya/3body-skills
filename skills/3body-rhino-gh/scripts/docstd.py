"""3BODY Rhino document standard: one .3dm holds the layers, locked base, views, spec and assets.

In Rhino (mcp run_python):
    import sys; sys.dont_write_bytecode = True; sys.path.insert(0, r"<this folder>")
    import docstd, json
    docstd.doc_setup(__rhino_doc__, {"paper": "A2", "views": ["plan"], "assets": {}})
    print(json.dumps(docstd.doc_check(__rhino_doc__)))

`doc` is a RhinoDoc, or any object with RhinoPort's methods (tests use a fake).
"""
import json
from pathlib import Path

STANDARD = Path(__file__).resolve().parents[2] / "3body-drafter" / "references" / "standard.json"
ROOT = "3BODY"
BASE = ROOT + "::BASE"
VIEWS = ROOT + "::2D"
SPEC_KEY, ASSETS_KEY = "3body.spec", "3body.assets"
DEFAULT_PAPER = "A2"
# index into standard.json lineweights_mm[paper]: 0 narrow, 1 wide, 2 extra-wide
TIERS = {BASE: 0, ROOT + "::MODEL": 1, ROOT + "::CUT": 2, VIEWS: 0, ROOT + "::ANNO": 0}


def _widths(paper):
    table = json.loads(STANDARD.read_text(encoding="utf-8"))["lineweights_mm"]
    for key, widths in table.items():
        if isinstance(widths, list) and paper in (key, *key.split("_")):
            return widths
    raise ValueError(f"unknown paper size {paper!r} in {STANDARD.name}")


class RhinoPort:
    """The only code that touches RhinoCommon."""
    def __init__(self, doc):
        import Rhino
        self.doc, self.rh = doc, Rhino

    def _layer(self, path):
        index = self.doc.Layers.FindByFullPath(path, -1)
        return self.doc.Layers[index] if index >= 0 else None

    def layer_names(self):
        return {x.FullPath for x in self.doc.Layers if not x.IsDeleted}

    def ensure_layer(self, path, width):
        parts = path.split("::")
        for i in range(len(parts)):
            if self._layer("::".join(parts[:i + 1])) is None:
                layer = self.rh.DocObjects.Layer()
                layer.Name = parts[i]
                if i:
                    layer.ParentLayerId = self._layer("::".join(parts[:i])).Id
                if self.doc.Layers.Add(layer) < 0:
                    raise RuntimeError(f"Rhino refused layer {path}")
        if width is not None:
            self._layer(path).PlotWeight = width

    def layer_width(self, path):
        return self._layer(path).PlotWeight

    def lock_layer(self, path):
        current = self.doc.Layers.CurrentLayer.FullPath
        if current == path or current.startswith(path + "::"):   # the current layer cannot be locked
            self.doc.Layers.SetCurrentLayerIndex(self.doc.Layers.FindByFullPath(ROOT, -1), True)
        layer = self._layer(path)
        layer.IsLocked = True
        layer.SetPersistentLocking(True)     # without it Rhino saves a child layer as unlocked

    def is_layer_locked(self, path):
        layer = self._layer(path)
        return layer.IsLocked and layer.GetPersistentLocking()

    def curves(self, path):
        want = self.doc.Layers.FindByFullPath(path, -1)
        settings = self.rh.DocObjects.ObjectEnumeratorSettings()
        settings.HiddenObjects = settings.LockedObjects = settings.NormalObjects = True
        settings.ObjectTypeFilter = self.rh.DocObjects.ObjectType.Curve
        locked = self.rh.DocObjects.ObjectMode.Locked
        return [(str(o.Id), o.Attributes.Mode == locked)
                for o in self.doc.Objects.GetObjectList(settings) if o.Attributes.LayerIndex == want]

    def lock_object(self, oid):
        import System
        if not self.doc.Objects.Lock(System.Guid(oid), True):    # True: also on a locked layer
            raise RuntimeError(f"Rhino refused to lock object {oid}")

    def named_views(self):
        table = self.doc.NamedViews
        return [table[i].Name for i in range(table.Count)]

    def add_named_view(self, name):
        """Snapshot of the active viewport; an existing named view is never overwritten."""
        view = self.doc.Views.ActiveView or list(self.doc.Views.GetViewList(True, False))[0]
        if self.doc.NamedViews.Add(name, view.ActiveViewportID) < 0:
            raise RuntimeError(f"Rhino refused named view {name}")

    def get_text(self, key):
        return self.doc.Strings.GetValue(key)

    def set_text(self, key, value):
        self.doc.Strings.SetString(key, value)


def _unset(port):
    """(path, tier) of sublayers under a standard layer that still have Rhino's default width 0."""
    for path in sorted(port.layer_names()):
        parent = "::".join(path.split("::")[:2])
        if path != parent and parent in TIERS and port.layer_width(path) == 0:
            yield path, TIERS[parent]


def _port(doc):
    return doc if hasattr(doc, "ensure_layer") else RhinoPort(doc)


def _read(port, key):
    """Parsed JSON object under a document user text key, or None if absent or broken."""
    try:
        value = json.loads(port.get_text(key) or "")
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def store_spec(doc, spec):
    """Write the drawing spec; spec["assets"] (the manifest) gets its own key and is kept if omitted."""
    port = _port(doc)
    rest = {k: v for k, v in spec.items() if k != "assets"}
    port.set_text(SPEC_KEY, json.dumps(rest, ensure_ascii=False))
    if "assets" in spec or _read(port, ASSETS_KEY) is None:
        port.set_text(ASSETS_KEY, json.dumps(spec.get("assets", {}), ensure_ascii=False))


def load_spec(doc):
    """The stored spec with its asset manifest under "assets", or None if the doc has no spec."""
    port = _port(doc)
    spec = _read(port, SPEC_KEY)
    return None if spec is None else {**spec, "assets": _read(port, ASSETS_KEY) or {}}


def doc_setup(doc, spec):
    """Create or repair the standard in `doc`; safe to repeat. Returns doc_check(doc)."""
    views = spec.get("views", [])
    if not all(isinstance(v, str) and v.strip() and "::" not in v for v in views):
        raise ValueError('spec["views"] must be a list of non-empty names without "::"')
    widths = _widths(spec.get("paper", DEFAULT_PAPER))      # fail before touching the doc
    port = _port(doc)
    for path, tier in TIERS.items():
        port.ensure_layer(path, widths[tier])
    for name in views:
        port.ensure_layer(f"{VIEWS}::{name}", widths[TIERS[VIEWS]])
        if name not in port.named_views():
            port.add_named_view(name)
    for path, tier in list(_unset(port)):
        port.ensure_layer(path, widths[tier])
    for path in [p for p in port.layer_names() if p == BASE or p.startswith(BASE + "::")]:
        for oid, locked in port.curves(path):
            if not locked:
                port.lock_object(oid)
    port.lock_layer(BASE)                                   # after its curves
    store_spec(port, spec)
    return doc_check(port)


def doc_check(doc):
    """JSON-ready result: {"ok", "missing": ["kind:what", ...], "views"}. Changes nothing."""
    port = _port(doc)
    layers = port.layer_names()
    spec = _read(port, SPEC_KEY)
    missing = [f"text:{k}" for k in (SPEC_KEY, ASSETS_KEY) if _read(port, k) is None]
    try:
        widths = _widths((spec or {}).get("paper", DEFAULT_PAPER))
    except ValueError:
        missing.append("paper:unknown")
        widths = _widths(DEFAULT_PAPER)
    views = list((spec or {}).get("views", []))
    views += sorted({p.split("::")[2] for p in layers if p.startswith(VIEWS + "::")} - set(views))
    expected = {**TIERS, **{f"{VIEWS}::{v}": TIERS[VIEWS] for v in views}}
    for path, tier in expected.items():
        if path not in layers:
            missing.append(f"layer:{path}")
        elif abs(port.layer_width(path) - widths[tier]) > 1e-6:
            missing.append(f"width:{path}")
    missing += [f"width:{p}" for p, _ in _unset(port) if p not in expected]
    if BASE in layers:
        if not port.is_layer_locked(BASE):
            missing.append(f"lock:{BASE}")
        for path in sorted(p for p in layers if p == BASE or p.startswith(BASE + "::")):
            missing += [f"lock:object:{oid}" for oid, locked in port.curves(path) if not locked]
    missing += [f"named_view:{v}" for v in views if v not in port.named_views()]
    return {"ok": not missing, "missing": missing, "views": views}
