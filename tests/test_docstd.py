"""V1: the Rhino document standard (rhino-gh/scripts/docstd.py), on a small fake doc.
Run: uv run --with pytest pytest -q tests/test_docstd.py"""
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True            # check_skills rejects __pycache__ in a skill
sys.path.insert(0, str(ROOT / "skills" / "3body-rhino-gh" / "scripts"))
STANDARD = json.loads((ROOT / "skills" / "3body-drafter" / "references" / "standard.json").read_text(encoding="utf-8"))

SPEC = {"paper": "A3", "views": ["plan", "section-a"],
        "assets": {"root": "D:/aset", "pat": ["beton.pat"], "note": "bahan: batu kali é"}}
LAYERS = ["3BODY::" + n for n in ("BASE", "MODEL", "CUT", "2D", "ANNO")]


class FakeDoc:
    """The port docstd needs. Mirrors Rhino: object lock is separate from layer lock."""
    def __init__(self):
        self.layers, self.objects, self.views, self.text = {}, {}, [], {}

    def layer_names(self):
        return set(self.layers)

    def ensure_layer(self, path, width):
        parts = path.split("::")
        for i in range(1, len(parts) + 1):
            self.layers.setdefault("::".join(parts[:i]), {"width": 0.0, "locked": False})
        if width is not None:
            self.layers[path]["width"] = width

    def layer_width(self, path):
        return self.layers[path]["width"]

    def lock_layer(self, path):
        self.layers[path]["locked"] = True

    def is_layer_locked(self, path):
        return self.layers[path]["locked"]

    def add_curve(self, oid, layer):
        self.ensure_layer(layer, None)
        self.objects[oid] = {"layer": layer, "locked": False}

    def curves(self, path):
        return [(k, o["locked"]) for k, o in self.objects.items() if o["layer"] == path]

    def lock_object(self, oid):
        self.objects[oid]["locked"] = True

    def named_views(self):
        return list(self.views)

    def add_named_view(self, name):
        self.views.append(name)

    def get_text(self, key):
        return self.text.get(key)

    def set_text(self, key, value):
        self.text[key] = value


def _ds():
    return importlib.import_module("docstd")


def test_a_empty_doc_reports_every_missing_item():
    result = _ds().doc_check(FakeDoc())
    json.dumps(result)
    assert result["ok"] is False
    expected = {f"layer:{p}" for p in LAYERS} | {"text:3body.spec", "text:3body.assets"}
    assert set(result["missing"]) == expected


def test_b_setup_then_check_passes_with_iso_widths():
    ds, doc = _ds(), FakeDoc()
    ds.doc_setup(doc, SPEC)
    assert ds.doc_check(doc) == {"ok": True, "missing": [], "views": SPEC["views"]}
    narrow, wide, extra = STANDARD["lineweights_mm"]["A3"]
    widths = {n: doc.layer_width(f"3BODY::{n}") for n in ("BASE", "MODEL", "CUT", "ANNO")}
    assert widths == {"BASE": narrow, "MODEL": wide, "CUT": extra, "ANNO": narrow}
    assert doc.layer_width("3BODY::2D::plan") == narrow
    ds.doc_setup(doc, SPEC)                                   # idempotent
    assert doc.views == SPEC["views"]
    doc.layers["3BODY::CUT"]["width"] = 9.0
    assert ds.doc_check(doc)["missing"] == ["width:3BODY::CUT"]


def test_c_base_layer_and_its_curves_are_locked():
    ds, doc = _ds(), FakeDoc()
    doc.add_curve("grid", "3BODY::BASE")
    doc.add_curve("site", "3BODY::BASE::site")
    doc.add_curve("wall", "3BODY::MODEL")
    doc.ensure_layer("3BODY::CUT::secondary", 0.35)           # the user's own width: kept
    ds.doc_setup(doc, SPEC)
    narrow = STANDARD["lineweights_mm"]["A3"][0]
    assert doc.layer_width("3BODY::BASE::site") == narrow     # unset sublayer takes the parent's
    assert doc.layer_width("3BODY::CUT::secondary") == 0.35
    assert doc.is_layer_locked("3BODY::BASE")
    assert [doc.objects[k]["locked"] for k in ("grid", "site", "wall")] == [True, True, False]
    doc.add_curve("axis", "3BODY::BASE")                      # drawn later, still unlocked
    doc.layers["3BODY::BASE"]["locked"] = False
    assert ds.doc_check(doc)["missing"] == ["lock:3BODY::BASE", "lock:object:axis"]


def test_d_spec_and_assets_round_trip_through_user_text():
    ds, doc = _ds(), FakeDoc()
    ds.store_spec(doc, SPEC)
    assert json.loads(doc.text["3body.assets"]) == SPEC["assets"]
    assert "assets" not in json.loads(doc.text["3body.spec"])
    assert ds.load_spec(doc) == SPEC
    ds.store_spec(doc, {"paper": "A2", "views": []})          # no assets given: manifest kept
    assert ds.load_spec(doc)["assets"] == SPEC["assets"]
    doc.text["3body.spec"] = "{broken"
    assert "text:3body.spec" in ds.doc_check(doc)["missing"]


def test_e_every_2d_sublayer_has_a_named_view():
    ds, doc = _ds(), FakeDoc()
    ds.doc_setup(doc, SPEC)
    narrow = STANDARD["lineweights_mm"]["A3"][0]
    doc.ensure_layer("3BODY::2D::extra", narrow)              # added by hand, no view
    doc.views.remove("plan")
    assert sorted(ds.doc_check(doc)["missing"]) == ["named_view:extra", "named_view:plan"]
    del doc.layers["3BODY::2D::section-a"]                    # spec view without its sublayer
    assert "layer:3BODY::2D::section-a" in ds.doc_check(doc)["missing"]


def test_rhino_port_lock_survives_save():
    """Observed in Rhino 8 (1 Dec): a child layer's IsLocked is saved only with persistent locking."""
    class Layer:
        FullPath, IsLocked, persistent = "3BODY", False, False
        def SetPersistentLocking(self, on): self.persistent = on
        def GetPersistentLocking(self): return self.persistent

    ds, base = _ds(), Layer()
    port = ds.RhinoPort.__new__(ds.RhinoPort)
    port._layer = lambda path: base
    port.doc = type("Doc", (), {"Layers": type("T", (), {"CurrentLayer": Layer()})()})()
    base.IsLocked = True                                      # locked now, lost on save
    assert port.is_layer_locked("3BODY::BASE") is False
    port.lock_layer("3BODY::BASE")
    assert (base.IsLocked, base.persistent) == (True, True)
    assert port.is_layer_locked("3BODY::BASE") is True
