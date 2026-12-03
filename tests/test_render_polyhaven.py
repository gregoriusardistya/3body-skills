"""R3 3body-render: Poly Haven fetcher (no network: `get` is faked) and the spec `assets` key."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import polyhaven as ph  # noqa: E402
import render_spec as rs  # noqa: E402

BYTES = b"pixels"
MD5 = hashlib.md5(BYTES).hexdigest()
U = "https://dl.polyhaven.org/file/x.jpg"
TEX = {k: {"1k": {"jpg": {"url": U, "md5": MD5}}} for k in ("Diffuse", "Rough", "nor_gl")}
HDRI = {"hdri": {"1k": {"hdr": {"url": "https://dl.polyhaven.org/file/s.hdr", "md5": MD5}}}}


def fake(files):
    calls = []

    def get(url):
        calls.append(url)
        return json.dumps(files).encode() if "/files/" in url else BYTES
    return get, calls


def test_texture_gives_three_maps_and_caches(tmp_path):
    get, calls = fake(TEX)
    got = ph.ensure("texture", "forest_ground_04", "1k", get=get, root=tmp_path)
    assert set(got) == {"diff", "rough", "nor"} and all(p.read_bytes() == BYTES for p in got.values())
    n = len(calls)
    ph.ensure("texture", "forest_ground_04", "1k", get=get, root=tmp_path)
    assert len(calls) == n + 1  # only the small /files JSON is read again


def test_hdri_gives_one_file(tmp_path):
    get, _ = fake(HDRI)
    assert set(ph.ensure("hdri", "misty_pines", "1k", get=get, root=tmp_path)) == {"hdri"}


def test_md5_mismatch_refused(tmp_path):
    bad = {k: {"1k": {"jpg": {"url": U, "md5": "0" * 32}}} for k in ("Diffuse", "Rough", "nor_gl")}
    with pytest.raises(ValueError, match="md5"):
        ph.ensure("texture", "a", "1k", get=fake(bad)[0], root=tmp_path)


def test_foreign_host_and_bad_id_refused(tmp_path):
    with pytest.raises(ValueError, match="refused"):
        ph._get("https://evil.example.com/a.jpg")
    with pytest.raises(ValueError, match="refused"):
        ph._get("http://dl.polyhaven.org/a.jpg")
    with pytest.raises(ValueError, match="bad asset"):
        ph.ensure("texture", "../x", "1k", get=fake(TEX)[0], root=tmp_path)


def test_assets_key_is_checked():
    data = rs.load_data()
    ok = {"hdri": "misty_pines", "res": "2k", "textures": {"forest-floor": "forest_ground_04"}}
    assert rs.check_assets(ok, data) == []
    assert any("assets id" in f for f in rs.check_assets({"hdri": "../x"}, data))
    assert any("not in materials.json" in f for f in rs.check_assets({"textures": {"nope": "a"}}, data))
    assert any("res" in f for f in rs.check_assets({"res": "9k"}, data))
    assert any("unknown" in f for f in rs.check_assets({"x": 1}, data))
