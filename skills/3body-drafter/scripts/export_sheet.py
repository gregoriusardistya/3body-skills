"""export_sheet.py - DXF -> editable PDF (real text, OCG layers, true paper size, ISO lineweights in mm) and layered SVG.
  python3 export_sheet.py set.pdf a.dxf b.dxf ...      -> ONE multi-page PDF, one layer panel for all pages
  python3 export_sheet.py --svg a.dxf [out.svg]          -> SVG with <g> per category/layer, <text> real
Text stays real text in the font of the DXF text style (embedded subset in the PDF, never outlined).
Layer groups: SHEET | TITLE | RASTER | HATCH | DRAWING | SYMBOL | DIMENSION | ANNOTATION | TEXT."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="export_sheet.py set.pdf a.dxf [b.dxf ...] | --svg a.dxf [out.svg]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import base64, io, json, math, os, re, zlib
import ezdxf
from ezdxf import colors as ezcolors, path as ezpath
import pikepdf
from pikepdf import Name, Dictionary, Array, String
import stylekit as SK

PT = 72 / 25.4
CAT = [("SHEET", ("A-SHEET",)), ("TITLE", ("A-TITLE",)), ("RASTER", ("A-BG", "A-RASTER")), ("HATCH", ("A-HATCH",)),
       ("DIMENSION", ("A-ANNO-DIM",)), ("TEXT", ("A-ANNO-TEXT",)),
       ("ANNOTATION", ("A-ANNO-LEAD", "A-ANNO-TAG", "A-ANNO-BREAK")), ("SYMBOL", ("A-ANNO-SYMB",))]
ORDER = ["SHEET", "TITLE", "RASTER", "HATCH", "DRAWING", "SYMBOL", "DIMENSION", "ANNOTATION", "TEXT"]
_PDF_SUB = str.maketrans({"\u2264": "<=", "\u2265": ">=", "\u2192": "->", "\u2190": "<-", "\u2260": "!=", "\u2013": "-", "\u2014": "-", "\u2026": "..."})

def category(layer):
    for c, pre in CAT:
        if layer.startswith(pre): return c
    return "DRAWING"

def dash_for(lt):
    u = lt.upper()
    if "CENTER" in u: return [10, 1.5, 2, 1.5]
    if "DASH" in u or "HIDDEN" in u: return [3, 1.2]
    if "DOT" in u: return [0.5, 1.5]
    return []

class Sheet:
    pass

def _parse_rgb(raw):
    if not raw: return None
    try:
        parts = [max(0, min(255, int(x.strip()))) for x in str(raw).split(",")]
        return tuple(parts[:3]) if len(parts) >= 3 else None
    except ValueError:
        return None

def _elw(e, lay):
    """entity lineweight (1/100 mm) wins over layer weight; 0/-1/-2/-3 = by layer"""
    v = e.dxf.get("lineweight", -1)
    return v / 100.0 if v and v > 0 else lay.get(e.dxf.layer, (0.25, "", 7))[0]

def _ergb(e, lay, default_ink, accent_rgb):
    tc = e.dxf.get("true_color", 0)
    if tc: return tuple(ezcolors.int2rgb(tc))
    raw_c = e.dxf.get("color", 256)
    if e.dxf.layer.startswith("X-ACC") and accent_rgb and raw_c in (7, 256): return accent_rgb
    c = lay.get(e.dxf.layer, (0.25, "", 7))[2] if raw_c == 256 else raw_c
    if 1 <= c <= 255 and c != 7: return tuple(ezcolors.aci2rgb(c))
    return default_ink

def load(path, scale=None):
    doc = ezdxf.readfile(path); msp = doc.modelspace(); S = scale or float(doc.header.get("$LTSCALE", 1))
    xs = []; ys = []
    for e in msp.query("LWPOLYLINE"):
        if e.dxf.layer == "A-SHEET-THIN":
            for p in e.get_points(): xs.append(p[0]); ys.append(p[1])
    paper_var = doc.header.custom_vars.get("3B_PAPER")
    if xs: W, H = float(max(xs) - min(xs)) / S, float(max(ys) - min(ys)) / S
    elif paper_var: W, H = map(float, paper_var.split("x"))
    else: raise ValueError(f"{path}: cannot determine paper size (no A-SHEET-THIN and no 3B_PAPER)")
    lay = {l.dxf.name: (l.dxf.lineweight / 100.0 if l.dxf.lineweight > 0 else 0.25, l.dxf.linetype, l.color) for l in doc.layers}
    bg_rgb = _parse_rgb(doc.header.custom_vars.get("3B_BG_RGB"))
    ink_rgb = _parse_rgb(doc.header.custom_vars.get("3B_INK_RGB")) or (0, 0, 0)
    accent_rgb = _parse_rgb(doc.header.custom_vars.get("3B_ACCENT_RGB"))
    frame_mode = doc.header.custom_vars.get("3B_FRAME") or ""
    prims = []; warn = set()
    if bg_rgb is not None:
        prims.append(("fill", "A-BG-GROUND", [[(0.0, 0.0), (W * S, 0.0), (W * S, H * S), (0.0, H * S)]], bg_rgb))
    rasters_raw = doc.header.custom_vars.get("3B_RASTERS")
    if rasters_raw:
        try:
            for item in json.loads(rasters_raw):
                rp = item.get("path", "")
                if rp and os.path.isfile(rp):
                    bx = item["box_mm"]
                    prims.append(("raster", item.get("layer", "A-RASTER-IMAGE"), (bx[0], bx[1], bx[2], bx[3], rp), None))
                else:
                    warn.add(f"raster file not found: {rp}")
        except ValueError:
            warn.add("invalid 3B_RASTERS metadata")
    def face(e, bold):
        name = e.dxf.get("style", "Standard"); font = doc.styles.get(name).dxf.font if name in doc.styles else ""
        path_f = SK.path_for(font)
        if not path_f: warn.add(f"font '{font}' of style {name} not found: default used")
        return path_f or SK.face(bold)
    def emit(e):
        t = e.dxftype(); L = e.dxf.layer
        if t in ("INSERT", "DIMENSION"):
            for v in e.virtual_entities(): emit(v)
            return
        if t == "POINT": return
        rgb = _ergb(e, lay, ink_rgb, accent_rgb)
        if t == "CIRCLE": prims.append(("circle", L, (e.dxf.center.x, e.dxf.center.y, e.dxf.radius), _elw(e, lay), rgb)); return
        if t in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "ELLIPSE", "SPLINE"):
            p = ezpath.make_path(e)
            for sp in p.sub_paths():
                pts = [(v.x, v.y) for v in sp.flattening(0.03 * S)]
                if len(pts) > 1: prims.append(("poly", L, pts, bool(sp.is_closed), _elw(e, lay), rgb))
            return
        if t == "HATCH":
            if not e.dxf.solid_fill: warn.add("pattern HATCH skipped (use vector fills)"); return
            subs = [[(v.x, v.y) for v in sp.flattening(0.03 * S)] for sp in ezpath.make_path(e).sub_paths()]
            prims.append(("fill", L, [s for s in subs if len(s) > 2], rgb)); return
        if t == "SOLID":
            v = [(e.dxf.vtx0.x, e.dxf.vtx0.y), (e.dxf.vtx1.x, e.dxf.vtx1.y), (e.dxf.vtx3.x, e.dxf.vtx3.y), (e.dxf.vtx2.x, e.dxf.vtx2.y)]
            prims.append(("fill", L, [v], rgb)); return
        if t == "TEXT":
            ha = e.dxf.get("halign", 0); va = e.dxf.get("valign", 0); p = e.dxf.align_point if (ha or va) else e.dxf.insert
            prims.append(("text", L, (p.x, p.y, e.dxf.height, e.dxf.text, e.dxf.get("rotation", 0), ha, va, face(e, "BOLD" in e.dxf.get("style", "").upper())), rgb)); return
        if t == "MTEXT":
            ap = e.dxf.get("attachment_point", 1); ha = {1: 0, 2: 1, 3: 2}[(ap - 1) % 3 + 1]; va = {0: 3, 1: 2, 2: 1}[(ap - 1) // 3]
            prims.append(("text", L, (e.dxf.insert.x, e.dxf.insert.y, e.dxf.char_height, e.plain_text().replace("\n", " "), e.dxf.get("rotation", 0), ha, va, face(e, False)), rgb)); return
        warn.add(f"skipped {t}")
    for e in msp: emit(e)
    sh = Sheet(); sh.W, sh.H, sh.S, sh.prims, sh.lay, sh.warn, sh.frame = W, H, S, prims, lay, warn, frame_mode
    return sh

def _tx(sh, x, y): return x / sh.S, y / sh.S
def _esc(s): return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
def _norm_pdf(s): return s.translate(_PDF_SUB).encode("latin-1", "replace").decode("latin-1")

def _valign_shift(ha, va):
    return -0.5 if (va == 2 or ha == 4) else (-1.0 if va == 3 else 0.0)

def pdf_page_stream(sh, ocg_names, font_names, image_names):
    """returns bytes of content stream; one OC block per DXF layer."""
    by = {}
    for p in sh.prims: by.setdefault(p[1], []).append(p)
    out = []
    for L in sorted(by, key=lambda l: (ORDER.index(category(l)), l)):
        lw, lt, _ = sh.lay.get(L, (0.25, "Continuous", 7)); d = dash_for(lt)
        cur_w = lw; cur_rgb = None
        out.append(f"/OC /{ocg_names[L]} BDC\n{lw * PT:.3f} w 0 J 1 j " + (f"[{' '.join(f'{x * PT:.2f}' for x in d)}] 0 d" if d else "[] 0 d") + "\n")
        for p in by[L]:
            rgb = p[-1]
            if rgb is not None and rgb != cur_rgb:
                r, g, b = (c / 255.0 for c in rgb)
                out.append(f"{r:.3f} {g:.3f} {b:.3f} RG {r:.3f} {g:.3f} {b:.3f} rg\n"); cur_rgb = rgb
            if p[0] in ("poly", "circle") and abs(p[3 if p[0] == "circle" else 4] - cur_w) > 1e-6:
                cur_w = p[3 if p[0] == "circle" else 4]; out.append(f"{cur_w * PT:.3f} w\n")
            if p[0] == "raster":
                x0, y0, x1, y1, rp = p[2]
                if rp in image_names:
                    out.append(f"q {(x1 - x0) * PT:.2f} 0 0 {(y1 - y0) * PT:.2f} {x0 * PT:.2f} {y0 * PT:.2f} cm /{image_names[rp]} Do Q\n")
            elif p[0] == "poly":
                pts = [_tx(sh, *q) for q in p[2]]
                out.append(f"{pts[0][0] * PT:.2f} {pts[0][1] * PT:.2f} m " + " ".join(f"{x * PT:.2f} {y * PT:.2f} l" for x, y in pts[1:]) + (" h S\n" if p[3] else " S\n"))
            elif p[0] == "circle":
                cx, cy, r = p[2]; cx, cy, r = cx / sh.S * PT, cy / sh.S * PT, r / sh.S * PT; k = 0.5523 * r
                out.append(f"{cx + r:.2f} {cy:.2f} m {cx + r:.2f} {cy + k:.2f} {cx + k:.2f} {cy + r:.2f} {cx:.2f} {cy + r:.2f} c {cx - k:.2f} {cy + r:.2f} {cx - r:.2f} {cy + k:.2f} {cx - r:.2f} {cy:.2f} c {cx - r:.2f} {cy - k:.2f} {cx - k:.2f} {cy - r:.2f} {cx:.2f} {cy - r:.2f} c {cx + k:.2f} {cy - r:.2f} {cx + r:.2f} {cy - k:.2f} {cx + r:.2f} {cy:.2f} c h S\n")
            elif p[0] == "fill":
                for sp in p[2]:
                    pts = [_tx(sh, *q) for q in sp]
                    out.append(f"{pts[0][0] * PT:.2f} {pts[0][1] * PT:.2f} m " + " ".join(f"{x * PT:.2f} {y * PT:.2f} l" for x, y in pts[1:]) + " h\n")
                out.append("f*\n")
            elif p[0] == "text":
                x, y, h, s, rot, ha, va, path = p[2]; cap_pt = h / sh.S * PT; fs = cap_pt / SK.cap(path); font = font_names[path]
                s_pdf = _norm_pdf(s); w = SK.width(s_pdf, path, fs)
                dx = {1: -w / 2, 4: -w / 2, 2: -w}.get(ha, 0.0); dy = _valign_shift(ha, va) * cap_pt
                a = math.radians(rot); c, sn = math.cos(a), math.sin(a); X, Y = x / sh.S * PT, y / sh.S * PT
                rc, gc, bc = ((c2 / 255.0 for c2 in rgb) if rgb else (0.0, 0.0, 0.0))
                out.append(f"q {rc:.3f} {gc:.3f} {bc:.3f} rg {rc:.3f} {gc:.3f} {bc:.3f} RG 0 w BT /{font} {fs:.2f} Tf 0 Tr {c:.4f} {sn:.4f} {-sn:.4f} {c:.4f} {X + dx * c - dy * sn:.2f} {Y + dx * sn + dy * c:.2f} Tm ({_esc(s_pdf)}) Tj ET Q\n")
        out.append("EMC\n")
    return "".join(out).encode("latin-1", "replace")

def embed_image(pdf, path):
    from PIL import Image
    with Image.open(path) as im:
        has_alpha = im.mode in ("RGBA", "LA") or "transparency" in im.info
        rgba = im.convert("RGBA" if has_alpha else "RGB")
        w, h = rgba.size
        if has_alpha:
            rgb_data = rgba.convert("RGB").tobytes()
            alpha_data = rgba.getchannel("A").tobytes()
        else:
            rgb_data = rgba.tobytes(); alpha_data = None
    stream = pikepdf.Stream(pdf, zlib.compress(rgb_data), Type=Name.XObject, Subtype=Name.Image, Width=w, Height=h,
                            ColorSpace=Name.DeviceRGB, BitsPerComponent=8, Filter=Name.FlateDecode)
    if alpha_data and any(b != 255 for b in alpha_data):
        smask = pikepdf.Stream(pdf, zlib.compress(alpha_data), Type=Name.XObject, Subtype=Name.Image, Width=w, Height=h,
                               ColorSpace=Name.DeviceGray, BitsPerComponent=8, Filter=Name.FlateDecode)
        stream.SMask = pdf.make_indirect(smask)
    return pdf.make_indirect(stream)

def embed_font(pdf, path, chars):
    """EMBED a subset TrueType so every viewer draws the glyphs itself: no base-14 substitution."""
    from fontTools import subset, ttLib
    psname = (ttLib.TTFont(path)["name"].getDebugName(6) or os.path.splitext(os.path.basename(path))[0]).replace(" ", ""); opt = subset.Options(); opt.notdef_outline = True; opt.layout_features = []; opt.name_IDs = [1, 2, 3, 4, 6]; opt.glyph_names = False
    cps = sorted({ord(_norm_pdf(c)) for c in chars} | set(range(32, 127)))
    ft = ttLib.TTFont(path); sub = subset.Subsetter(opt); sub.populate(unicodes=cps); sub.subset(ft); buf = io.BytesIO(); ft.save(buf); data = buf.getvalue()
    full = ttLib.TTFont(path); upm = full["head"].unitsPerEm; cmap = full.getBestCmap(); hm = full["hmtx"]
    def w(cp):
        g = cmap.get(cp); return int(round(hm[g][0] * 1000 / upm)) if g else 0
    widths = [w(cp) if cp in cps else 0 for cp in range(32, 256)]
    hh = full["hhea"]; os2 = full["OS/2"]; bb = full["head"]
    desc = Dictionary(Type=Name.FontDescriptor, FontName=Name("/" + psname), Flags=32, FontBBox=Array([int(bb.xMin * 1000 / upm), int(bb.yMin * 1000 / upm), int(bb.xMax * 1000 / upm), int(bb.yMax * 1000 / upm)]),
                      ItalicAngle=0, Ascent=int(hh.ascent * 1000 / upm), Descent=int(hh.descent * 1000 / upm), CapHeight=int(getattr(os2, "sCapHeight", 716) * 1000 / upm), StemV=80 if "Bold" not in psname else 140,
                      FontFile2=pdf.make_stream(data))
    desc = pdf.make_indirect(desc)
    return pdf.make_indirect(Dictionary(Type=Name.Font, Subtype=Name.TrueType, BaseFont=Name("/" + psname), FirstChar=32, LastChar=255, Widths=Array(widths), FontDescriptor=desc, Encoding=Name.WinAnsiEncoding))

def write_pdf(out, sheets, title="", author="", subject=""):
    pdf = pikepdf.new(); names = {}; ocgs = {}
    allL = sorted({l for sh in sheets for l in {p[1] for p in sh.prims}}, key=lambda l: (ORDER.index(category(l)), l))
    for i, L in enumerate(allL):
        names[L] = f"L{i}"; ocgs[L] = pdf.make_indirect(Dictionary(Type=Name.OCG, Name=String(f"{category(L)} | {L}"), Intent=Name.View))
    used = {}; r_paths = sorted({p[2][4] for sh in sheets for p in sh.prims if p[0] == "raster"})
    for sh in sheets:
        for p in sh.prims:
            if p[0] == "text": used.setdefault(p[2][7], set()).update(_norm_pdf(p[2][3]))
    fnames = {path: f"F{i}" for i, path in enumerate(sorted(used), 1)}
    fonts = {path: embed_font(pdf, path, used[path]) for path in fnames}
    inames = {rp: f"Im{i}" for i, rp in enumerate(r_paths, 1)}
    images = {}
    for rp, nm in inames.items():
        try: images[rp] = embed_image(pdf, rp)
        except Exception as exc:
            for sh in sheets: sh.warn.add(f"raster embed failed for {rp}: {exc}")
    inames = {rp: nm for rp, nm in inames.items() if rp in images}
    for sh in sheets:
        pdf.add_blank_page(page_size=(float(sh.W) * PT, float(sh.H) * PT)); pg = pdf.pages[-1]
        props = Dictionary({f"/{names[L]}": ocgs[L] for L in {p[1] for p in sh.prims}})
        page_fonts = {f"/{fnames[p[2][7]]}": fonts[p[2][7]] for p in sh.prims if p[0] == "text"}
        page_imgs = {f"/{inames[p[2][4]]}": images[p[2][4]] for p in sh.prims if p[0] == "raster" and p[2][4] in inames}
        res = Dictionary(Font=Dictionary(page_fonts), Properties=props)
        if page_imgs: res.XObject = Dictionary(page_imgs)
        pg.Resources = res
        pg.Contents = pdf.make_stream(pdf_page_stream(sh, names, fnames, inames))
    order = Array()
    for c in reversed(ORDER):
        sub = [ocgs[L] for L in allL if category(L) == c]
        if sub: order.append(Array([String(c)] + sub))
    pdf.Root.OCProperties = Dictionary(OCGs=Array(list(ocgs.values())), D=Dictionary(Order=order, ON=Array(list(ocgs.values())), BaseState=Name.ON))
    with pdf.open_metadata() as m:
        m["dc:title"] = title or "Working drawing"; m["dc:creator"] = [author or "3body-labs 3body-drafter"]
    pdf.docinfo["/Title"] = title or "Working drawing"; pdf.docinfo["/Subject"] = subject or "DRAFT - not verified by engineer"
    if sheets and sheets[0].frame: pdf.docinfo["/Keywords"] = f"3B_FRAME={sheets[0].frame}"
    pdf.save(out)

def _hex(rgb):
    return "#%02x%02x%02x" % (rgb or (0, 0, 0))

def write_svg(out, sh):
    f = lambda v: f"{v:.3f}"; P = lambda x, y: f"{f(x / sh.S)},{f(sh.H - y / sh.S)}"
    by = {}
    for p in sh.prims: by.setdefault(p[1], []).append(p)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="{f(sh.W)}mm" height="{f(sh.H)}mm" viewBox="0 0 {f(sh.W)} {f(sh.H)}">']
    for c in ORDER:
        Ls = sorted(l for l in by if category(l) == c)
        if not Ls: continue
        o.append(f'<g id="{c}" inkscape:groupmode="layer" inkscape:label="{c}">')
        for L in Ls:
            lw, lt, _ = sh.lay.get(L, (0.25, "Continuous", 7)); d = dash_for(lt)
            o.append(f'<g id="{L}" inkscape:label="{L}" fill="none" stroke="#000" stroke-width="{lw}" stroke-linecap="butt" stroke-linejoin="round"' + (f' stroke-dasharray="{" ".join(map(str, d))}"' if d else "") + ">")
            for p in by[L]:
                col = _hex(p[-1])
                if p[0] == "raster":
                    x0, y0, x1, y1, rp = p[2]
                    ext = os.path.splitext(rp)[1].lower().lstrip(".") or "png"
                    mime = "jpeg" if ext == "jpg" else ext
                    b64 = base64.b64encode(open(rp, "rb").read()).decode("ascii")
                    o.append(f'<image x="{f(x0)}" y="{f(sh.H - y1)}" width="{f(x1 - x0)}" height="{f(y1 - y0)}" preserveAspectRatio="none" href="data:image/{mime};base64,{b64}"/>')
                elif p[0] == "poly":
                    sw = f' stroke-width="{p[4]}"' if abs(p[4] - lw) > 1e-6 else ""
                    sc = f' stroke="{col}"' if col != "#000000" else ""
                    o.append(f'<path{sw}{sc} d="M' + " L".join(P(*q) for q in p[2]) + ("Z" if p[3] else "") + '"/>')
                elif p[0] == "circle":
                    sw = f' stroke-width="{p[3]}"' if abs(p[3] - lw) > 1e-6 else ""
                    sc = f' stroke="{col}"' if col != "#000000" else ""
                    o.append(f'<circle{sw}{sc} cx="{f(p[2][0] / sh.S)}" cy="{f(sh.H - p[2][1] / sh.S)}" r="{f(p[2][2] / sh.S)}"/>')
                elif p[0] == "fill":
                    o.append(f'<path fill="{col}" stroke="none" fill-rule="evenodd" d="' + " ".join("M" + " L".join(P(*q) for q in sp) + "Z" for sp in p[2]) + '"/>')
                elif p[0] == "text":
                    x, y, h, s, rot, ha, va, path = p[2]; cap_mm = h / sh.S; fs = cap_mm / SK.cap(path); bold = SK.is_bold(path)
                    anc = {0: "start", 1: "middle", 4: "middle", 2: "end"}.get(ha, "start")
                    ys = y / sh.S + _valign_shift(ha, va) * cap_mm
                    tr = f' transform="rotate({-rot} {f(x / sh.S)} {f(sh.H - ys)})"' if abs(rot) > 0.5 else ""
                    s2 = s.replace("&", "&amp;").replace("<", "&lt;")
                    o.append(f'<text x="{f(x / sh.S)}" y="{f(sh.H - ys)}" font-size="{f(fs)}" text-anchor="{anc}" fill="{col}" stroke="none" font-family="{SK.family(path)}, sans-serif"' + (' font-weight="bold"' if bold else "") + f'{tr}>{s2}</text>')
            o.append("</g>")
        o.append("</g>")
    o.append("</svg>"); open(out, "w", encoding="utf-8").write("\n".join(o))

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--svg":
        sh = load(a[1]); out = a[2] if len(a) > 2 else os.path.splitext(a[1])[0] + ".svg"; write_svg(out, sh); print(out, sorted(sh.warn))
    else:
        shs = [load(p) for p in a[1:]]; write_pdf(a[0], shs); print(a[0], len(shs), "pages;", sorted({w for s in shs for w in s.warn}))
