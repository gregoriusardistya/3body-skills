"""stylekit.py - style as data: font, text sizes and line floor come from references/standard.json; frame and font choice from the user's spec.
The frame is ALWAYS the user's answer (never defaulted). The font defaults to the one named in standard.json, and the build says so."""
import json, os, sys
from functools import lru_cache
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
STD = json.loads(Path(HERE, "..", "references", "standard.json").read_text(encoding="utf-8"))
TEXT = STD["text_mm"]
STYLE = STD["font"]["dxf_styles"]                     # {"regular": name, "bold": name}
FONT_DIR = os.path.join(HERE, "..", "assets", "fonts")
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

def faces(name):
    """family name or .ttf path -> (regular, bold) file paths."""
    bundled = STD["font"]["bundled"].get(name)
    if bundled: pair = tuple(os.path.join(FONT_DIR, bundled[k]) for k in ("regular", "bold"))
    elif os.path.isfile(name): pair = (os.path.abspath(name),) * 2
    else: pair = (_system_font(name, "normal"), _system_font(name, "bold"))
    for p in pair:
        if not p.lower().endswith(".ttf") or "glyf" not in _ttf(p): stop(f"font is not a TrueType .ttf (cannot be embedded): {p}")
    return pair

def set_font(name=None):
    global _current
    if not name:
        name = STD["font"]["default"]
        print(f"style.font not given: using default {name} ({STD['font']['default_kind']})")
    _current = faces(name)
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
    set_font((spec.get("style") or {}).get("font"))
    return frame

def path_for(font):
    """font file named by a DXF text style -> path, or None when this machine does not have it."""
    for p in (font, os.path.join(FONT_DIR, os.path.basename(font))):
        if os.path.isfile(p) and p.lower().endswith(".ttf"): return os.path.abspath(p)
    from matplotlib import font_manager as fm
    low = os.path.basename(font).lower()
    return next((f.fname for f in fm.fontManager.ttflist if os.path.basename(f.fname).lower() == low), None)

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
