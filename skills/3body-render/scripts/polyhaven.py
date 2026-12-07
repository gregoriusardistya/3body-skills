"""Fetch CC0 assets (HDRI sky, PBR textures) from the public Poly Haven API and cache them on disk.

Usage:
    py -3 polyhaven.py hdri misty_pines          prints the local file paths as JSON
    py -3 polyhaven.py texture forest_ground_04
The owner approved Poly Haven (CC0) downloads on 2026-12-02. Only api.polyhaven.com and dl.polyhaven.org
are contacted. Each file is checked against the MD5 that the API gives. Cache: %LOCALAPPDATA%/3body/polyhaven."""
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.polyhaven.com"
HOSTS = {"api.polyhaven.com", "dl.polyhaven.org"}
RESOLUTIONS = ("1k", "2k", "4k")
ID_RE = re.compile(r"^[a-z0-9_]+$")
# map name in the Poly Haven "files" JSON for a texture -> our short name
TEXTURE_MAPS = {"diff": "Diffuse", "rough": "Rough", "nor": "nor_gl", "disp": "Displacement"}


def cache_dir():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "3body" / "polyhaven"


def pick(files, kind, res):
    """Return {name: {"url", "md5"}} for one asset from its /files JSON. Pure; raises KeyError if res is absent."""
    if kind == "hdri":
        return {"hdri": files["hdri"][res]["hdr"]}
    return {k: files[v][res]["jpg"] for k, v in TEXTURE_MAPS.items() if k != "disp" or v in files}  # not all have height


def _get(url):
    if urllib.parse.urlparse(url).hostname not in HOSTS or not url.startswith("https://"):
        raise ValueError(f"refused: {url} is not a Poly Haven https address")
    req = urllib.request.Request(url, headers={"User-Agent": "3body-render/0.1"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def ensure(kind, asset_id, res="2k", get=_get, root=None):
    """Download (once) and return {name: local Path}. kind is 'hdri' or 'texture'."""
    if kind not in ("hdri", "texture") or not ID_RE.match(asset_id) or res not in RESOLUTIONS:
        raise ValueError(f"bad asset request: {kind} {asset_id} {res}")
    folder = (root or cache_dir()) / asset_id
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, f in pick(json.loads(get(f"{API}/files/{asset_id}")), kind, res).items():
        path = folder / f"{name}_{res}{Path(f['url']).suffix}"
        if not path.is_file():
            data = get(f["url"])
            if hashlib.md5(data).hexdigest() != f["md5"]:
                raise ValueError(f"md5 mismatch for {f['url']}")
            path.write_bytes(data)
        out[name] = path
    return out


def main(argv=None):
    argv = argv or sys.argv[1:]
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if len(argv) < 2:
        print(__doc__)
        return 2
    print(json.dumps({k: str(v) for k, v in ensure(argv[0], argv[1], *argv[2:3]).items()}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
