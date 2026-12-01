"""V3: the user's asset folder (spec assets.root) is asked for, resolved and indexed; the plugin ships no images or fonts.
Run: uv run --with-requirements skills/3body-drafter/requirements.txt --with pytest pytest -q tests/test_assets_intake.py"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent
SCRIPTS = PLUGIN / "skills" / "3body-drafter" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import assets_intake as AI  # noqa: E402


def library(root, *files):
    for rel in files:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(b"x")
    return {"assets": {"root": str(root)}}


def cli(tmp_path, spec, *args):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPTS / "assets_intake.py"), "--spec", str(path), *args],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    return r.returncode, json.loads(r.stdout)


@pytest.mark.parametrize("spec", [{}, {"assets": {}}, {"assets": {"root": " "}},
                                  {"assets": {"root": "relative/folder"}}, {"assets": {"root": "Z:/no/such/folder"}}])
def test_build_without_a_usable_root_exits_2_and_asks(tmp_path, spec):
    code, out = cli(tmp_path, spec)
    assert code == 2 and out["ok"] is False
    assert "assets.root" in out["question"] and "?" in out["question"] and "builtin" in out["question"]


def test_builtin_is_an_explicit_choice_with_nothing_indexed(tmp_path):
    code, out = cli(tmp_path, {"assets": {"root": "builtin"}})
    assert code == 0 and out["root"] == "builtin" and out["template"] is None
    assert not any(out["assets"].values())


def test_index_is_by_folder_and_extension(tmp_path):
    root = tmp_path / "lib"
    spec = library(root, "Templates/KAT.af", "Templates/readme.txt", "Textures/wood/oak.JPG", "Entourage/tree.png",
                   "+900 Hatch CAD/b.pat", "Hatches/a.PAT", "_dari-plugin/fonts/F.ttf", "_dari-plugin/style-refs/ref.png",
                   "Collages/c.png", "loose.pat")
    code, out = cli(tmp_path, spec)
    assert code == 0 and Path(out["root"]) == root.resolve()
    assert Path(out["template"]) == (root / "Templates/KAT.af").resolve()
    assert out["assets"] == {"template": ["Templates/KAT.af"], "textures": ["Textures/wood/oak.JPG"],
                             "entourage": ["Entourage/tree.png"], "pat": ["+900 Hatch CAD/b.pat", "Hatches/a.PAT"],
                             "fonts": ["_dari-plugin/fonts/F.ttf"]}
    spec["assets"]["folders"] = {"entourage": ["Collages"]}              # the user's own folder names
    code, out = cli(tmp_path, spec, "--only", "entourage")
    assert code == 0 and out["assets"] == {"entourage": ["Collages/c.png"]}


def test_template_is_never_guessed(tmp_path):
    spec = library(tmp_path, "Templates/a.af", "Templates/b.af")
    assert AI.index(spec)["template"] is None                            # two candidates: the user picks
    spec["assets"]["template"] = "Templates/b.af"
    assert Path(AI.index(spec)["template"]) == (tmp_path / "Templates/b.af").resolve()
    spec["assets"]["template"] = "Templates/gone.af"
    code, out = cli(tmp_path, spec)
    assert code == 2 and "gone.af" in out["question"]


def test_spec_read_from_document_user_text_resolves(tmp_path):
    import docstd
    from test_docstd import SPEC, FakeDoc
    doc = FakeDoc()
    docstd.doc_setup(doc, {**SPEC, "assets": {"root": str(tmp_path)}})
    assert AI.resolve_root(docstd.load_spec(doc)) == tmp_path.resolve()


def test_default_font_comes_from_the_asset_folder_or_asks(tmp_path, monkeypatch):
    import stylekit as SK
    monkeypatch.delenv("3BODY_ASSETS", raising=False)
    monkeypatch.setattr(SK, "_installed", lambda name: None)
    with pytest.raises(SystemExit) as stop:
        SK.faces("LiberationSans")
    assert stop.value.code == 2
    names = SK.STD["font"]["files"]["LiberationSans"]
    library(tmp_path, *(f"_dari-plugin/fonts/{n}" for n in names.values()))
    monkeypatch.setattr(SK, "_check_ttf", lambda path: None)             # the fixture files are not real fonts
    pair = SK.faces("LiberationSans", {"root": str(tmp_path)})
    assert [Path(p).name for p in pair] == [names["regular"], names["bold"]]
    assert all(Path(p).is_relative_to(tmp_path.resolve()) for p in pair)


def test_plugin_ships_no_style_refs_or_fonts():
    shipped = [p.relative_to(PLUGIN).as_posix() for p in (PLUGIN / "skills").rglob("*")
               if p.suffix.lower() in (".ttf", ".otf") or "style-refs" in p.parts]
    assert not shipped, shipped
    texts = [p for p in (PLUGIN / "skills").rglob("*") if p.suffix in (".md", ".json", ".py")]
    stale = [p.name for p in texts if any(s in p.read_text(encoding="utf-8") for s in ("assets/style-refs", "assets/fonts", "../fonts/"))]
    assert not stale, stale
