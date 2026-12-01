"""stylekit.py - style as data: font, text sizes and line floor come from references/standard.json; frame and font choice from the user's spec.
The frame is ALWAYS the user's answer (never defaulted). The font defaults to the one named in standard.json, and the build says so."""
import json, os, sys
import assets_intake as AI
from functools import lru_cache
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
STD = json.loads(Path(HERE, "..", "references", "standard.json").read_text(encoding="utf-8"))
TEXT = STD["text_mm"]
STYLE = STD["font"]["dxf_styles"]                     # {"regular": name, "bold": name}
QUESTION = "frame? " + " | ".join(STD["sheet"]["frame_options"])
_current = None                                       # (regular path, bold path)

def stop(msg):
    print(msg); sys.exit(2)

def check_frame(value):
    """returns the frame choice, or exits 2 with the question. kop:<path> must be an existing DXF."""
    if isinstance(value, str) and value.startswith("kop:"):
        if value.lower().endswith(".dxf") and os.path.isfile(value[4:]): return value
        stop(f"kop file not found or not a .dxf: {value[4:]}\n{QUESTION}")
    if value not in STD["sheet"]["frame_options"][:-1]: stop(QUESTION)
    return value

def margins(frame):
    """(left, bottom, top, right) paper mm for a checked frame choice."""
    m = STD["sheet"]["margins_mm"][STD["sheet"]["frame_margins"][frame.split(":")[0]]]
    return m["left"], m["bottom"], m["top"], m["right"]

def _system_font(family, weight):
    from matplotlib import font_manager as fm
    try: return fm.findfont(fm.FontProperties(family=family, weight=weight), fallback_to_default=False)
    except ValueError: stop(f"font not found: '{family}'. Give an installed TrueType family or a .ttf path in style.font.")

def _installed(file_name):
    from matplotlib import font_manager as fm
    return next((f.fname for f in fm.fontManager.ttflist if os.path.basename(f.fname).lower() == file_name.lower()), None)

def _user_files(files, assets):
    """(regular, bold) of a named font: the fonts folders of assets.root (else env 3BODY_ASSETS), else installed."""
    assets = assets if (assets or {}).get("root") else {"root": os.environ.get("3BODY_ASSETS")}
    if assets["root"] not in (None, AI.BUILTIN):
        try: root = AI.resolve_root({"assets": assets})
        except ValueError as e: stop(str(e))
        where, ext = AI.KINDS["fonts"]
        have = {os.path.basename(p): str(root / p) for p in AI.files(root, assets.get("folders", {}).get("fonts", where), ext)}
        if all(f in have for f in files): return tuple(have[f] for f in files)
    pair = tuple(map(_installed, files))
    if not all(pair): stop(f"font files {files} not found. Which folder is assets.root (they go in its Fonts folder)? Or name an installed font in style.font.")
    return pair

def faces(name, assets=None):
    """family name or .ttf path -> (regular, bold) file paths."""
    named = STD["font"]["files"].get(name)
    if named: pair = _user_files([named[k] for k in ("regular", "bold")], assets)
    elif os.path.isfile(name): pair = (os.path.abspath(name),) * 2
    else: pair = (_system_font(name, "normal"), _system_font(name, "bold"))
    for p in pair: _check_ttf(p)
    return pair

def _check_ttf(p):
    if not p.lower().endswith(".ttf") or "glyf" not in _ttf(p): stop(f"font is not a TrueType .ttf (cannot be embedded): {p}")

def set_font(name=None, assets=None):
    global _current
    if not name:
        name = STD["font"]["default"]
        print(f"style.font not given: using default {name} ({STD['font']['default_kind']})")
    _current = faces(name, assets)
    return _current

def face(bold=False):
    return (_current or set_font())[1 if bold else 0]

def from_argv(argv):
    """pops '--spec file.json' from argv, checks sheet.frame (exit 2 + question), sets style.font. Returns the frame."""
    spec = {}
    if "--spec" in argv:
        i = argv.index("--spec")
        try:
            with open(argv[i + 1], encoding="utf-8") as f: spec = json.load(f)
        except (IndexError, OSError, ValueError) as e: stop(f"cannot read --spec: {e}")
        del argv[i:i + 2]
    frame = check_frame((spec.get("sheet") or {}).get("frame"))
    set_font((spec.get("style") or {}).get("font"), spec.get("assets"))
    return frame

def path_for(font):
    """font file named by a DXF text style -> path, or None when this machine does not have it."""
    if os.path.isfile(font) and font.lower().endswith(".ttf"): return os.path.abspath(font)
    return _installed(os.path.basename(font))

def apply_font(doc):
    """every text style of the document uses the chosen font; adds the kit's regular and bold styles."""
    reg, bold = face(), face(True)
    ref = lambda p: os.path.basename(p) if path_for(os.path.basename(p)) else p      # CAD convention: file name when resolvable
    for st in doc.styles: st.dxf.font = ref(reg)
    for key, path in (("regular", reg), ("bold", bold)):
        if STYLE[key] not in doc.styles: doc.styles.add(STYLE[key], font=ref(path))

@lru_cache(maxsize=None)
def _ttf(path):
    from fontTools import ttLib
    return ttLib.TTFont(path)

def cap(path):
    """cap height / em of the font file (DXF text height is the cap height)."""
    f = _ttf(path); return f["glyf"][f.getBestCmap()[ord("H")]].yMax / f["head"].unitsPerEm

def width(s, path, size):
    """advance width of s at the given em size (same unit as size)."""
    f = _ttf(path); cmap, hm = f.getBestCmap(), f["hmtx"]
    return sum(hm[cmap.get(ord(c), ".notdef")][0] for c in s) * size / f["head"].unitsPerEm

def is_bold(path):
    return _ttf(path)["OS/2"].usWeightClass >= 600

def family(path):
    return _ttf(path)["name"].getDebugName(1)
