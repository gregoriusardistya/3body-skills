"""D1: drafter style is data (references/standard.json), checked on a real J1 build.
Run: uv run --with-requirements skills/3body-drafter/requirements.txt --with pytest pytest -q tests/test_drafter_style.py"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import ezdxf
import pytest

SKILL = Path(__file__).resolve().parent.parent / "skills" / "3body-drafter"
SCRIPTS = SKILL / "scripts"
QUESTION = "frame? iso5457 | office | none | kop:<path>"
FONT_NAMES = re.compile(r"liberation|helvetica|arial|dejavu|isocp|osifont|bahnschrift|opensans", re.I)
SIZE_NAMES = re.compile(r"^(h|h_\w+|\w+_h|height|char_height|fontsize|dimtxt|TXT)$", re.I)
TEXT_FLOOR, LINE_FLOOR = 2.5, 13          # mm paper; DXF lineweight in 1/100 mm
OTHER_FONT = "DejaVu Serif"               # ships with matplotlib, so it resolves on every machine


def _literal(node):
    """True if the expression carries a non-zero number (a hard-coded size)."""
    return any(isinstance(n, ast.Constant) and type(n.value) in (int, float) and 0.01 < abs(n.value) != 1
               for n in ast.walk(node))


def _size_literals(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.keyword) and n.arg and SIZE_NAMES.match(n.arg) and _literal(n.value):
            yield n.value.lineno, n.arg
        elif isinstance(n, ast.arguments):
            pos = n.posonlyargs + n.args
            pairs = list(zip(pos[len(pos) - len(n.defaults):], n.defaults)) + list(zip(n.kwonlyargs, n.kw_defaults))
            for a, d in pairs:
                if d is not None and SIZE_NAMES.match(a.arg) and _literal(d):
                    yield d.lineno, a.arg
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id != "h" and SIZE_NAMES.match(t.id) and _literal(n.value):   # bare h = geometry
                    yield n.lineno, t.id
        elif isinstance(n, ast.Compare) and re.search(r"\.dxf\.(char_)?height", ast.unparse(n)) \
                and any(_literal(c) for c in n.comparators):
            yield n.lineno, "text height threshold"


def _env():
    return dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")


def run(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True,
                          text=True, encoding="utf-8", env=_env(), timeout=300)


@lru_cache(maxsize=None)
def asset_root():
    """a stand-in for the user's asset folder: the default font's file names, filled with DejaVu (ships with matplotlib)."""
    from matplotlib import font_manager as fm
    root = Path(tempfile.mkdtemp(prefix="3b-assets-"))
    (root / "Fonts").mkdir()
    names = json.loads((SKILL / "references" / "standard.json").read_text(encoding="utf-8"))["font"]["files"]["LiberationSans"]
    for key, weight in (("regular", "normal"), ("bold", "bold")):
        shutil.copy(fm.findfont(fm.FontProperties(family="DejaVu Sans", weight=weight)), root / "Fonts" / names[key])
    return str(root)


def build(folder, spec):
    spec = {"assets": {"root": asset_root()}, **spec}
    path = folder / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return run("example_section.py", "notes", folder, "--spec", path)


def built(tmp_path_factory, spec):
    out = tmp_path_factory.mktemp("j1")
    r = build(out, spec)
    assert r.returncode == 0, r.stdout + r.stderr
    return ezdxf.readfile(out / "J1_notes.dxf"), r.stdout + r.stderr, out


@pytest.fixture(scope="module")
def j1(tmp_path_factory):
    return built(tmp_path_factory, {"sheet": {"frame": "office"}})


def texts(doc):
    """every TEXT/MTEXT with its owner: modelspace entities, plus the values inside DIMENSION entities."""
    for e in doc.modelspace():
        if e.dxftype() in ("TEXT", "MTEXT"):
            yield e, False
        elif e.dxftype() == "DIMENSION":
            for v in e.virtual_entities():
                if v.dxftype() in ("TEXT", "MTEXT"):
                    yield v, True


def height_mm(e, scale):
    return (e.dxf.height if e.dxftype() == "TEXT" else e.dxf.char_height) / scale


def test_1_no_font_or_text_size_literal_in_scripts():
    hits = []
    for p in sorted(SCRIPTS.glob("*.py")):
        src = p.read_text(encoding="utf-8")
        hits += [f"{p.name}:{i} font name" for i, line in enumerate(src.splitlines(), 1) if FONT_NAMES.search(line)]
        hits += [f"{p.name}:{i} size literal ({what})" for i, what in _size_literals(ast.parse(src))]
    assert not hits, f"{len(hits)} literals outside standard.json:\n" + "\n".join(hits)


@pytest.mark.parametrize("spec", [{}, {"sheet": {}}, {"sheet": {"frame": "a4box"}}])
def test_2_build_without_frame_exits_2_and_asks(tmp_path, spec):
    r = build(tmp_path, spec)
    assert r.returncode == 2, f"exit {r.returncode}: {r.stdout}{r.stderr}"
    assert QUESTION in r.stdout + r.stderr
    assert not list(tmp_path.glob("*.dxf")), "a drawing was written without a frame answer"


def test_3_all_text_on_one_layer(j1):
    doc = j1[0]
    found = [(e, dim) for e, dim in texts(doc) if not dim]
    assert any("OWNER" in e.dxf.text for e, _ in found if e.dxftype() == "TEXT"), "title block not covered"
    bad = sorted({(e.dxf.layer, e.dxf.text[:30]) for e, _ in found if e.dxf.layer != "A-ANNO-TEXT"})
    assert not bad, f"{len(bad)} texts off A-ANNO-TEXT: {bad[:5]}"


def _assert_font(doc, regular_prefix):
    styles = {s.dxf.name: Path(s.dxf.font).name for s in doc.styles}
    wrong = {n: f for n, f in styles.items() if not f.startswith(regular_prefix)}
    assert not wrong, f"styles not in {regular_prefix}: {wrong}"
    used = {e.dxf.style for e, _ in texts(doc)}
    assert used <= set(styles), f"text uses undefined styles: {used - set(styles)}"


def test_4_every_style_uses_the_requested_font(j1, tmp_path_factory):
    doc, log, _ = j1
    _assert_font(doc, "LiberationSans")
    assert "default" in log.lower() and "LiberationSans" in log, f"default font not announced: {log}"
    doc, log, out = built(tmp_path_factory, {"sheet": {"frame": "iso5457"}, "style": {"font": OTHER_FONT}})
    _assert_font(doc, "DejaVuSerif")
    assert "default" not in log.lower()
    r = run("export_sheet.py", out / "set.pdf", out / "J1_notes.dxf")
    assert r.returncode == 0, r.stderr
    import pypdf
    fonts = pypdf.PdfReader(out / "set.pdf").pages[0]["/Resources"]["/Font"]
    names = [str(f.get_object()["/BaseFont"]) for f in fonts.values()]
    assert names and all("DejaVuSerif" in n for n in names), f"PDF embeds {names}"


def test_5_text_and_line_floors(j1, tmp_path):
    doc, _, out = j1
    scale = float(doc.header["$LTSCALE"])
    small = [(round(height_mm(e, scale), 2), e.dxf.get("text", "")[:30]) for e, _ in texts(doc)
             if height_mm(e, scale) < TEXT_FLOOR - 1e-6]
    assert not small, f"{len(small)} texts under {TEXT_FLOOR} mm: {small[:5]}"
    thin = [(l.dxf.name, l.dxf.lineweight) for l in doc.layers if 0 <= l.dxf.lineweight < LINE_FLOOR]
    blocks = [e for b in doc.blocks for e in b]
    thin += [(e.dxftype(), e.dxf.lineweight) for e in blocks if 0 <= e.dxf.get("lineweight", -1) < LINE_FLOOR]
    assert not thin, f"lines under 0.13 mm: {thin[:5]}"
    std = json.loads((SKILL / "references" / "standard.json").read_text(encoding="utf-8"))
    assert std["text_mm"]["floor"] == TEXT_FLOOR and std["lineweights"]["floor_mm"] == LINE_FLOOR / 100
    sizes = [v for k, v in std["text_mm"].items() if isinstance(v, (int, float))]
    assert min(sizes) >= TEXT_FLOOR, std["text_mm"]
    assert run("verify_dxf.py", out / "J1_notes.dxf").returncode == 0
    doc2 = ezdxf.readfile(out / "J1_notes.dxf")
    doc2.modelspace().add_text("SMALL", height=2.2 * scale, dxfattribs={"layer": "A-ANNO-TEXT"}).set_placement((3000, 3000))
    doc2.saveas(tmp_path / "small.dxf")
    r = run("verify_dxf.py", tmp_path / "small.dxf")
    assert r.returncode == 1 and "text too small" in r.stdout, r.stdout
