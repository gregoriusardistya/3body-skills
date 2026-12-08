"""references/spec.md must match render_spec.check: its example passes, and its key table names every key the code reads."""
import json
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "3body-render"
sys.path.insert(0, str(SKILL / "scripts"))
import render_spec as rs  # noqa: E402

DOC = (SKILL / "references" / "spec.md").read_text(encoding="utf-8")
TOP = {"planting", "version", "engine", "model", "output", "views", "mood", "sun", "materials", "extras", "quality", "scene", "assets",
       "purpose", "project", "site", "people"}


def example():
    block = re.search(r"```json\n(.*?)\n```", DOC, re.S)
    return json.loads(block.group(1))


def table_keys():
    return set(re.findall(r"^\| `([a-z_.\[\]]+)` \|", DOC, re.M))


def resolve(spec, dotted):
    node = spec
    for part in dotted.replace("[]", ".0").split("."):
        node = node[int(part)] if part.isdigit() else node[part]
    return node


def test_example_passes_check(tmp_path):
    spec = example()
    model = tmp_path / "site.glb"
    model.write_bytes(b"x")
    spec["model"] = spec["planting"]["placements"] = spec["site"]["plate"]["path"] = str(model)
    assert rs.check(spec) == []


def test_every_table_key_is_in_the_example():
    spec = example()
    for key in table_keys():
        resolve(spec, key)  # KeyError names the key the example lacks


def test_table_names_every_key_the_code_reads():
    keys = table_keys()
    assert TOP <= keys
    assert {f"scene.{k}" for k in [*rs.SCENE_EXTRA, "ground_layers"]} <= keys
    assert {f"assets.{k}" for k in rs.ASSET_KEYS} <= keys
    assert {f"output.{k}" for k in ("dir", "width", "height", "format")} <= keys
    assert {f"sun.{k}" for k in ("lat", "lon", "datetime", "tz")} <= keys
    assert {f"project.{k}" for k in ("context", "ignore", "north_deg", "location")} <= keys


def test_no_table_key_is_unknown_to_the_code():
    unknown = [k for k in table_keys() if k.split(".")[0].removesuffix("[]") not in TOP]
    assert unknown == []
