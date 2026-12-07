"""Read the user's own asset library (any catalogue in the format of references/asset-library.md) and pick
an asset for each render role. Read only: this module never writes, moves or packs a library file.

Root, first found: spec `assets.library.root`, env BODY3_ASSETS, user config `<LOCALAPPDATA>/3body/assets.json`
{"root": ..., "ids": {role: id}}. No root: every role keeps its procedural asset (trace `asset_fallback`).
The plugin holds roles with generic queries only (../data/assets.json); chosen ids live in the spec or the user
config (spec ids win) and go into the trace.

Usage:
    py -3 asset_library.py find --category vegetation/trees --name poplar      JSON list of rows
    py -3 asset_library.py get <id>                                            JSON row with absolute paths
    py -3 asset_library.py resolve spec.json                                   role -> id for that spec"""
import argparse
import json
import os
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
CATALOGUE = Path("_katalog") / "catalog.jsonl"
IMAGE_ROLES = {"diff": ("_diff", "_color."), "rough": ("_rough",),
               "nor": ("_nor_gl", "_normalgl", "_nor_1k", "_nor_2k", "_nor_4k"), "disp": ("_disp", "_displacement")}


def roles(root=DATA):
    return json.loads((root / "assets.json").read_text(encoding="utf-8"))


def config_dir():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "3body"


def user_config(name):
    p = config_dir() / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def settings(spec_library=None):
    """{root: Path | None, ids: {role: id}, source: spec | env | config | none}."""
    spec_library, cfg = spec_library or {}, user_config("assets")
    for source, root in (("spec", spec_library.get("root")), ("env", os.environ.get("BODY3_ASSETS")),
                         ("config", cfg.get("root"))):
        if root:
            break
    else:
        source, root = "none", None
    return {"root": Path(root) if root else None, "ids": {**cfg.get("ids", {}), **spec_library.get("ids", {})},
            "source": source}


def _low(v):
    return [v.lower()] if isinstance(v, str) else [x.lower() for x in v or []]


class Catalogue:
    def __init__(self, root, rows):
        self.root, self.rows = Path(root), sorted(rows, key=lambda r: r["id"])
        self._by_id = {r["id"]: r for r in self.rows}

    def find(self, category=None, tags=None, name=None):
        """Rows that match every given filter: category prefix, all tags (any case), name substring (any case)."""
        return [r for r in self.rows if (not category or r["category"].startswith(category))
                and (not tags or set(_low(tags)) <= {t.lower() for t in r.get("tags") or []})
                and (not name or name.lower() in r["name"].lower())]

    def get(self, asset_id):
        """Row with absolute blend_path and file_path (the rel_path file, e.g. an .hdr), or None."""
        r = self._by_id.get(asset_id)
        if r is None:
            return None
        return {"id": r["id"], "name": r["name"], "license": r["license"], "sha256": r.get("sha256"),
                "category": r["category"], "blend_path": str(self.root / r["blend_path"]),
                "file_path": str(self.root / r["rel_path"])}

    def rank(self, role):
        """Rows for a role {category?, name_any?, tags_any?}, best first. An earlier name_any word scores more;
        each tags_any hit adds one. With name_any or tags_any, a row must match at least one of them."""
        names, tags = _low(role.get("name_any")), set(_low(role.get("tags_any")))
        scored = []
        for r in self.find(category=role.get("category")):
            low = r["name"].lower()
            s = next((10 * (len(names) - i) for i, n in enumerate(names) if n in low), 0)
            s += len(tags & {t.lower() for t in r.get("tags") or []})
            if s or not (names or tags):
                scored.append((-s, r["id"], r))
        return [r for _, _, r in sorted(scored, key=lambda t: t[:2])]

    def query(self, role):
        hits = self.rank(role)
        return self.get(hits[0]["id"]) if hits else None


def load(root):
    """Catalogue at root, or None when the root or its catalogue file is missing."""
    if root is None or not (Path(root) / CATALOGUE).is_file():
        return None
    with open(Path(root) / CATALOGUE, encoding="utf-8") as f:
        return Catalogue(root, [json.loads(line) for line in f if line.strip()])


def resolve(data, cat, species=(), materials=(), mood=None, people=False, ids=None):
    """({trees: {species: asset}, materials: {preset: asset}, hdri: asset, people: asset}, [fallback labels]).
    Only species, presets and moods with a bound role take part. Ids by role name win over the query."""
    ids, bind, used, fallback = ids or {}, data["bind"], {}, []

    def one(role_name):
        role = data["roles"].get(role_name)
        if cat is None or role is None:
            return None
        hit = cat.get(ids[role_name]) if role_name in ids else cat.query(role)
        return hit and {**hit, "role": role_name, **({"tint": role["tint"]} if "tint" in role else {})}

    wanted = [(g, n, bind[g][n]) for g, names in (("trees", species), ("materials", materials))
              for n in dict.fromkeys(names) if n in bind[g]]
    hdri_role = bind["hdri"].format(mood=(mood or "").replace("-", "_"))
    if mood and hdri_role in data["roles"]:
        wanted.append(("hdri", mood, hdri_role))
    if people:
        wanted.append(("people", None, bind["people"]))
    for group, n, role_name in wanted:
        hit = one(role_name)
        if not hit:
            fallback.append(f"{group}.{n}" if n else group)
        elif group in ("trees", "materials"):
            used.setdefault(group, {})[n] = hit
        else:
            used[group] = hit
    return used, fallback


def _flat(used):
    return [a for v in used.values() for a in (v.values() if "id" not in v else [v])]


def licences(used):
    """[{id, license, sha256}] of each used asset once, sorted by id."""
    once = {a["id"]: {"id": a["id"], "license": a["license"], "sha256": a["sha256"]} for a in _flat(used)}
    return [once[k] for k in sorted(once)]


def role_ids(used):
    """{role: id} of the assets in use, for the trace."""
    return dict(sorted((a["role"], a["id"]) for a in _flat(used)))


def image_roles(names):
    """{diff, rough, nor, disp}: image names of a PBR material by their suffix (diffuse counts as diff)."""
    out = {}
    for n in names:
        for role, keys in IMAGE_ROLES.items():
            if role not in out and any(k in n.lower() for k in keys):
                out[role] = n
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("find", "get", "resolve"))
    ap.add_argument("arg", nargs="?", help="asset id (get) or spec.json (resolve)")
    ap.add_argument("--category")
    ap.add_argument("--tags", nargs="*")
    ap.add_argument("--name")
    a = ap.parse_args(argv)
    spec = json.loads(Path(a.arg).read_text(encoding="utf-8")) if a.cmd == "resolve" else {}
    st = settings((spec.get("assets") or {}).get("library"))
    cat = load(st["root"])
    if cat is None:
        print(json.dumps({"error": "no library: set spec assets.library.root, env BODY3_ASSETS or "
                                   f"{config_dir() / 'assets.json'} with the folder that holds {CATALOGUE.as_posix()}"}))
        return 2
    if a.cmd == "resolve":
        sc, ex = spec.get("scene") or {}, spec.get("extras", [])
        used, fb = resolve(roles(), cat, species=(sc.get("trees") or {}).get("species", []) if "trees" in ex else [],
                           materials=list((spec.get("materials") or {}).values()) + ["forest-floor", "path-soil"],
                           mood=spec.get("mood"), people="people" in ex and bool(sc.get("people")), ids=st["ids"])
        res = {"source": st["source"], "asset_roles": role_ids(used), "asset_fallback": fb}
    else:
        res = cat.get(a.arg) if a.cmd == "get" else cat.find(a.category, a.tags, a.name)
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return 0 if res else 1


if __name__ == "__main__":
    sys.exit(main())
