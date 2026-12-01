"""assets_intake.py - the user's asset folder (spec assets.root): ask for it, resolve it, index it.

    py -3 assets_intake.py --spec spec.json [--only template,pat]

JSON on stdout; exit 2 with the question when assets.root (or a named assets.template) is unusable.
spec may be a file or, inside Rhino, docstd.load_spec(doc) (Document User Text) passed to index().
assets.root: an absolute folder, or "builtin" (the user's choice of Rhino's own patterns, nothing to index).
Optional: assets.template (path under root; needed when Templates holds more than one) and
assets.folders ({kind: [folder, ...]}) for the user's own folder names."""
import argparse
import json
import os
import sys
from pathlib import Path

BUILTIN = "builtin"
ASK_ROOT = ('spec assets.root is missing or not a folder. Which folder (absolute path) holds your template, textures, '
            'entourage, hatch .pat files and fonts? (or "builtin" to use Rhino\'s own patterns)')
_IMAGES = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp")
KINDS = {  # kind: (folders under root, searched with their subfolders; extensions)
    "template": (("Templates",), (".af", ".aftemplate")),
    "textures": (("Textures",), _IMAGES),
    "entourage": (("Entourage",), _IMAGES + (".svg", ".af", ".dwg")),
    "pat": (("+900 Hatch CAD", "Hatches", "Patterns"), (".pat",)),
    "fonts": (("Fonts", "_dari-plugin/fonts"), (".ttf", ".otf")),
}


def resolve_root(spec):
    """"builtin" or the resolved folder; ValueError carrying the question otherwise."""
    root = str((spec.get("assets") or {}).get("root") or "").strip()
    if root == BUILTIN:
        return BUILTIN
    if not root or not Path(root).is_absolute() or not Path(root).is_dir():
        raise ValueError(ASK_ROOT + (f" Got: {root}" if root else ""))
    return Path(root).resolve()


def files(root, folders, extensions):
    """sorted paths relative to root of the files with these extensions inside these folders."""
    return sorted((Path(d, f).relative_to(root).as_posix() for folder in folders
                   for d, _, names in os.walk(root / folder) for f in names
                   if f.lower().endswith(extensions)), key=str.lower)


def index(spec, only=None):
    """{"ok", "root", "template": absolute path or None, "assets": {kind: [relative paths]}}."""
    root, assets = resolve_root(spec), spec.get("assets") or {}
    folders = assets.get("folders") or {}
    found = {k: [] if root == BUILTIN else files(root, folders.get(k, where), ext)
             for k, (where, ext) in KINDS.items() if not only or k in only}
    template = None
    if root != BUILTIN and "template" in found:
        named = assets.get("template")
        if named:
            path = (root / named).resolve()
            if not path.is_file() or not path.is_relative_to(root):
                raise ValueError(f"assets.template {named} is not a file under {root}. Which template should be used?")
            template = str(path)
        elif len(found["template"]) == 1:           # several: never guess, the user names one
            template = str(root / found["template"][0])
    return {"ok": True, "root": str(root), "template": template, "assets": found}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spec", required=True, help="drawing spec JSON holding assets.root")
    ap.add_argument("--only", help="comma-separated kinds: " + ",".join(KINDS))
    args = ap.parse_args(argv)
    only = args.only.split(",") if args.only else None
    if only and set(only) - set(KINDS):
        ap.error(f"unknown kind in --only: {args.only}")
    try:
        result = index(json.loads(Path(args.spec).read_text(encoding="utf-8")), only)
    except OSError as e:
        ap.error(f"cannot read --spec: {e}")
    except ValueError as e:                         # includes malformed JSON
        result = {"ok": False, "question": str(e)}
    print(json.dumps(result))                       # ASCII-safe on any console
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
