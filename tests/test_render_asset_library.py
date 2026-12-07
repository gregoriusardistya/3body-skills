"""3body-render asset library: any user's catalogue, read only. The plugin holds roles and generic queries;
root and chosen ids come from the spec, env BODY3_ASSETS or the user config outside the plugin."""
import json
import re
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "3body-render"
sys.path.insert(0, str(SKILL / "scripts"))
import asset_library as al  # noqa: E402
import blender_client as bc  # noqa: E402

ROWS = [
    {"id": "t_poplar", "name": "High Quality Poplar Tree", "license": "Royalty-Free", "category": "vegetation/trees",
     "tags": ["poplar", "tree"], "sha256": "a1", "rel_path": "T/poplar.blend", "blend_path": "T/poplar.blend"},
    {"id": "t_alder", "name": "Black Alder Large", "license": "Royalty-Free", "category": "vegetation/trees",
     "tags": ["Alder", "Tree"], "sha256": "a2", "rel_path": "T/alder.blend", "blend_path": "T/alder.blend"},
    {"id": "m_leaves", "name": "Forest Leaves 02", "license": "CC0", "category": "materials/paving_ground",
     "tags": ["leaves", "forest floor"], "sha256": "b1", "rel_path": "M/fl.blend", "blend_path": "M/fl.blend"},
    {"id": "h_forest", "name": "Autumn Forest 04", "license": "CC0", "category": "hdri/golden_hour",
     "tags": ["forest"], "sha256": "c1", "rel_path": "H/af_4k.hdr", "blend_path": "H/af.blend"},
    {"id": "p_luke", "name": "Luke Casual Man", "license": "Royalty-Free", "category": "people/realistic_3d",
     "tags": ["man", "standing"], "sha256": "d1", "rel_path": "P/luke.blend", "blend_path": "P/luke.blend"},
]
DATA = {"roles": {"tree_pale_trunk": {"category": "vegetation/trees", "name_any": ["birch", "poplar", "alder"]},
                  "tree_conifer": {"category": "vegetation/trees", "name_any": ["pine"]},
                  "ground_forest": {"category": "materials/paving_ground", "name_any": ["forest leaves"], "tint": 0.9},
                  "person_standing": {"category": "people/", "tags_any": ["standing"]},
                  "hdri_forest_sun": {"category": "hdri/", "tags_any": ["forest"]}},
        "bind": {"trees": {"birch": "tree_pale_trunk", "pine": "tree_conifer"},
                 "materials": {"forest-floor": "ground_forest"}, "people": "person_standing", "hdri": "hdri_{mood}"}}


@pytest.fixture
def lib(tmp_path):
    (tmp_path / "_katalog").mkdir()
    (tmp_path / "_katalog" / "catalog.jsonl").write_text("\n".join(json.dumps(r) for r in ROWS) + "\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def home(tmp_path, monkeypatch):
    """An empty user config folder (LOCALAPPDATA/3body) and no env overrides."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    for k in ("BODY3_ASSETS", "BODY3_BLENDER_EXE"):
        monkeypatch.delenv(k, raising=False)
    (tmp_path / "appdata" / "3body").mkdir(parents=True)
    return tmp_path / "appdata" / "3body"


def test_root_order_spec_then_env_then_user_config(home, monkeypatch):
    assert al.settings()["root"] is None and al.settings()["source"] == "none"
    (home / "assets.json").write_text(json.dumps({"root": "cfg", "ids": {"tree_conifer": "c1"}}), encoding="utf-8")
    assert (al.settings()["root"], al.settings()["source"]) == (Path("cfg"), "config")
    monkeypatch.setenv("BODY3_ASSETS", "env")
    assert al.settings()["root"] == Path("env")
    s = al.settings({"root": "spec", "ids": {"tree_pale_trunk": "s1"}})
    assert (s["root"], s["source"]) == (Path("spec"), "spec")
    assert s["ids"] == {"tree_conifer": "c1", "tree_pale_trunk": "s1"}  # spec ids win, config ids stay


def test_load_missing_catalogue_gives_none(tmp_path):
    assert al.load(tmp_path / "nothing") is None and al.load(None) is None


def test_find_and_get(lib):
    cat = al.load(lib)
    assert [r["id"] for r in cat.find(category="vegetation/trees")] == ["t_alder", "t_poplar"]
    assert [r["id"] for r in cat.find(tags=["alder"])] == ["t_alder"]
    e = cat.get("t_poplar")
    assert e["blend_path"] == str(lib / "T/poplar.blend") and e["file_path"] == str(lib / "T/poplar.blend")
    assert (e["license"], e["sha256"]) == ("Royalty-Free", "a1") and cat.get("nope") is None


def test_rank_prefers_the_earlier_name_and_needs_a_match(lib):
    cat = al.load(lib)
    assert [r["id"] for r in cat.rank(DATA["roles"]["tree_pale_trunk"])] == ["t_poplar", "t_alder"]
    assert cat.rank(DATA["roles"]["tree_conifer"]) == []
    assert cat.query(DATA["roles"]["person_standing"])["id"] == "p_luke"


def test_resolve_binds_species_presets_mood_and_people(lib):
    used, fallback = al.resolve(DATA, al.load(lib), species=["birch", "pine"], materials=["forest-floor", "bark"],
                                mood="forest-sun", people=True)
    assert used["trees"]["birch"]["id"] == "t_poplar" and used["trees"]["birch"]["role"] == "tree_pale_trunk"
    assert used["materials"]["forest-floor"]["tint"] == 0.9
    assert used["people"]["id"] == "p_luke" and used["hdri"]["file_path"].endswith("af_4k.hdr")
    assert fallback == ["trees.pine"]  # bark has no role: never a library asset, so not a fallback


def test_ids_by_role_win_and_unknown_ids_fall_back(lib):
    used, fb = al.resolve(DATA, al.load(lib), species=["birch"], ids={"tree_pale_trunk": "t_alder"})
    assert used["trees"]["birch"]["id"] == "t_alder" and not fb
    used, fb = al.resolve(DATA, al.load(lib), species=["birch"], ids={"tree_pale_trunk": "gone"})
    assert fb == ["trees.birch"] and used == {}


def test_no_catalogue_means_every_bound_role_falls_back():
    used, fb = al.resolve(DATA, None, species=["birch"], materials=["forest-floor"], mood="forest-sun", people=True)
    assert used == {} and fb == ["trees.birch", "materials.forest-floor", "hdri.forest-sun", "people"]


def test_licences_and_role_ids_for_the_trace(lib):
    used, _ = al.resolve(DATA, al.load(lib), species=["birch"], materials=["forest-floor"])
    assert al.licences(used) == [{"id": "m_leaves", "license": "CC0", "sha256": "b1"},
                                 {"id": "t_poplar", "license": "Royalty-Free", "sha256": "a1"}]
    assert al.role_ids(used) == {"ground_forest": "m_leaves", "tree_pale_trunk": "t_poplar"}


def test_image_roles():
    assert al.image_roles(["x_rough.png", "x_nor_gl.png", "x_disp.png", "x_diffuse.png"]) == {
        "diff": "x_diffuse.png", "rough": "x_rough.png", "nor": "x_nor_gl.png", "disp": "x_disp.png"}


def test_module_never_writes():
    src = Path(al.__file__).read_text(encoding="utf-8")
    for bad in ('"w"', "'w'", '"a"', "write_text", "write_bytes", "shutil", "unlink", "rename("):
        assert bad not in src


def test_plugin_data_holds_roles_and_queries_only():
    data = json.loads((SKILL / "data" / "assets.json").read_text(encoding="utf-8"))
    assert "library_root" not in data and set(data) <= {"_doc", "roles", "bind"}
    assert all(set(r) <= {"category", "tags_any", "name_any", "tint"} for r in data["roles"].values())
    bound = {*data["bind"]["trees"].values(), *data["bind"]["materials"].values(), data["bind"]["people"]}
    assert bound <= set(data["roles"])


DRIVE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]")


def test_no_plugin_file_names_a_machine_path_or_the_owner_library():
    hits = []
    for p in SKILL.rglob("*"):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix in {".py", ".md", ".json", ".txt"}:
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if DRIVE.search(line) or re.search(r"galileo", line, re.I):
                    hits.append(f"{p.relative_to(SKILL)}:{n}")
    assert not hits, hits


def test_blender_exe_order_env_config_path(home, tmp_path, monkeypatch):
    monkeypatch.setattr(bc.shutil, "which", lambda name: None)
    with pytest.raises(FileNotFoundError, match="BODY3_BLENDER_EXE"):
        bc.blender_exe()
    monkeypatch.setattr(bc.shutil, "which", lambda name: "/usr/bin/blender")
    assert bc.blender_exe() == "/usr/bin/blender"
    (home / "config.json").write_text(json.dumps({"blender_exe": "cfg/blender"}), encoding="utf-8")
    assert bc.blender_exe() == "cfg/blender"
    monkeypatch.setenv("BODY3_BLENDER_EXE", "env/blender")
    assert bc.blender_exe() == "env/blender"


def _spec(tmp_path, assets):
    m = tmp_path / "m.glb"
    m.write_bytes(b"x")
    return {"engine": "blender", "model": str(m), "mood": "forest-sun", "assets": assets,
            "output": {"dir": str(tmp_path), "width": 800, "height": 800},
            "views": [{"name": "v", "camera": {"source": "explicit", "eye": [0, -20, 2], "target": [0, 0, 2], "lens": "natural-35"}}]}


@pytest.mark.parametrize("library,ok", [({}, True), ({"root": "lib", "ids": {"tree_pale_trunk": "x"}}, True),
                                         ({"ids": {"trees.birch": "x"}}, False), ({"root": 3}, False), ({"other": 1}, False)])
def test_spec_assets_library_is_checked(tmp_path, library, ok):
    import render_spec as rs
    bad = [f for f in rs.check(_spec(tmp_path, {"library": library})) if "library" in f]
    assert (bad == []) is ok, bad


@pytest.mark.parametrize("n,ok", [(128, True), (0, False), (5000, False), ("64", False)])
def test_spec_output_samples(tmp_path, n, ok):
    import render_spec as rs
    spec = _spec(tmp_path, {})
    spec["output"]["samples"] = n
    assert ([f for f in rs.check(spec) if "samples" in f] == []) is ok
