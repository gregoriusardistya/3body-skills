"""asset_lib.py - resolve drawing assets (hatch pattern files, trees, figures, textures, haze, shadows, line art, title blocks) for this skill AND for Lagrange.
Search order (first hit wins): 1) path the user named in this chat  2) env 3BODY_ASSETS (shared personal library)  3) <skill>/assets/library (bundled core).
Never invent an asset: if nothing resolves, ASK the user (see ask_user_text) and continue with a documented fallback (vector fill from hatches.py)."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="asset_lib.py", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import json, os
CORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "library")
def roots(user_path=None):
    r = []
    if user_path: r.append(user_path)
    if os.environ.get("3BODY_ASSETS"): r.append(os.environ["3BODY_ASSETS"])
    r.append(CORE); return [x for x in r if os.path.isdir(x)]
def manifest(user_path=None):
    """merged manifest; earlier roots override later ids. each asset gets '_root' (abs path of its library)."""
    seen = {}; 
    for root in roots(user_path):
        mf = os.path.join(root, "library.json")
        if not os.path.isfile(mf): continue
        for a in json.load(open(mf, encoding="utf-8")).get("assets", []):
            if a["id"] not in seen: seen[a["id"]] = dict(a, _root=os.path.abspath(root))
    return seen
def find(kind=None, id=None, user_path=None):
    m = manifest(user_path)
    if id: a = m.get(id); return [a] if a else []
    return [a for a in m.values() if kind is None or a["type"] == kind]
def path_of(a): return os.path.normpath(os.path.join(a["_root"], a["file"]))
def ask_user_text(kind):
    return (f"Belum ada aset '{kind}' di library. Mau pakai (a) library hatch/aset milik lu (sebut folder atau kirim file .pat/.dxf/.svg), "
            f"(b) set bawaan skill (vector fill: beton, spesi, trasram, batu kali, bata, baja, tanah, kerikil), atau (c) tanpa pola (garis kontur saja)?")
if __name__ == "__main__":
    for a in manifest().values(): print(a["id"], a["type"], path_of(a), os.path.isfile(path_of(a)))
