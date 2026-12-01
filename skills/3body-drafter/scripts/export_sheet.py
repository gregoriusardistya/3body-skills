"""export_sheet.py - DXF -> editable PDF (real text, OCG layers, true paper size, ISO lineweights in mm) and layered SVG.
  python3 export_sheet.py set.pdf a.dxf b.dxf ...      -> ONE multi-page PDF, one layer panel for all pages
  python3 export_sheet.py --svg a.dxf [out.svg]          -> SVG with <g> per category/layer, <text> real
Why not matplotlib: it turns text into curves, writes lineweights in points at the wrong size, ignores layers, and sizes the page by model mm.
Text stays real text in the font of the DXF text style (embedded subset in the PDF, never outlined): editable in Illustrator, Affinity, Inkscape; Canva import unverified.
Layer groups: SHEET | TITLE | DRAWING | HATCH | ANNOTATION(text, leader) | DIMENSION | SYMBOL   (names in CATEGORY)."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="export_sheet.py set.pdf a.dxf [b.dxf ...] | --svg a.dxf [out.svg]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import sys, math, os, re, json
import ezdxf
from ezdxf import path as ezpath
import pikepdf
from pikepdf import Name, Dictionary, Array, String
import stylekit as SK

PT = 72 / 25.4
CAT = [("SHEET", ("A-SHEET",)), ("TITLE", ("A-TITLE",)), ("HATCH", ("A-HATCH",)), ("DIMENSION", ("A-ANNO-DIM",)),
       ("ANNOTATION", ("A-ANNO-TEXT", "A-ANNO-LEAD", "A-ANNO-TAG", "A-ANNO-BREAK")), ("SYMBOL", ("A-ANNO-SYMB",))]
def category(layer):
    for c, pre in CAT:
        if layer.startswith(pre): return c
    return "DRAWING"
ORDER = ["SHEET", "TITLE", "HATCH", "DRAWING", "SYMBOL", "DIMENSION", "ANNOTATION"]   # stacking, bottom -> top: frame, kop, hatch, drawing, symbols, dimensions, text

def dash_for(lt):
    u = lt.upper()
    if "CENTER" in u: return [10, 1.5, 2, 1.5]
    if "DASH" in u or "HIDDEN" in u: return [3, 1.2]
    if "DOT" in u: return [0.5, 1.5]
    return []

class Sheet:
    pass

def _elw(e, lay):
    """entity lineweight (1/100 mm) wins over layer weight; 0/-1/-2/-3 = by layer"""
    v = e.dxf.get("lineweight", -1)
    return v / 100.0 if v and v > 0 else lay.get(e.dxf.layer, (0.25, ""))[0]

def load(path, scale=None):
    doc = ezdxf.readfile(path); msp = doc.modelspace(); S = scale or float(doc.header.get("$LTSCALE", 1))
    xs = []; ys = []
    for e in msp.query("LWPOLYLINE"):
        if e.dxf.layer == "A-SHEET-THIN":
            for p in e.get_points(): xs.append(p[0]); ys.append(p[1])
    if xs: W, H = float(max(xs) - min(xs)) / S, float(max(ys) - min(ys)) / S
    else: W, H = map(float, doc.header.custom_vars.get("3B_PAPER").split("x"))      # frame none / user kop
    lay = {l.dxf.name: (l.dxf.lineweight / 100.0 if l.dxf.lineweight > 0 else 0.25, l.dxf.linetype) for l in doc.layers}
    prims = []; warn = set()
    def face(e, bold):
        name = e.dxf.get("style", "Standard"); font = doc.styles.get(name).dxf.font if name in doc.styles else ""
        path = SK.path_for(font)
        if not path: warn.add(f"font '{font}' of style {name} not found: default used")
        return path or SK.face(bold)
    def emit(e, tag=None):
        t = e.dxftype(); L = e.dxf.layer
        if t in ("INSERT", "DIMENSION"):
            for v in e.virtual_entities(): emit(v)
            return
        if t == "CIRCLE": prims.append(("circle", L, (e.dxf.center.x, e.dxf.center.y, e.dxf.radius), _elw(e, lay))); return
        if t in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "ELLIPSE", "SPLINE"):
            p = ezpath.make_path(e)
            for sp in p.sub_paths():
                pts = [(v.x, v.y) for v in sp.flattening(0.03 * S)]
                if len(pts) > 1: prims.append(("poly", L, pts, bool(sp.is_closed), _elw(e, lay)))
            return
        if t == "HATCH":
            if not e.dxf.solid_fill: warn.add("pattern HATCH skipped (use vector fills)"); return
            subs = [[(v.x, v.y) for v in sp.flattening(0.03 * S)] for sp in ezpath.make_path(e).sub_paths()]
            prims.append(("fill", L, [s for s in subs if len(s) > 2])); return
        if t == "SOLID":
            v = [(e.dxf.vtx0.x, e.dxf.vtx0.y), (e.dxf.vtx1.x, e.dxf.vtx1.y), (e.dxf.vtx3.x, e.dxf.vtx3.y), (e.dxf.vtx2.x, e.dxf.vtx2.y)]
            prims.append(("fill", L, [v])); return
        if t == "TEXT":
            ha = e.dxf.get("halign", 0); p = e.dxf.align_point if ha else e.dxf.insert
            prims.append(("text", L, (p.x, p.y, e.dxf.height, e.dxf.text, e.dxf.get("rotation", 0), ha, face(e, "BOLD" in e.dxf.get("style", "").upper())))); return
        if t == "MTEXT":
            ap = e.dxf.get("attachment_point", 1); ha = {1: 0, 2: 1, 3: 2}[(ap - 1) % 3 + 1]
            h = e.dxf.char_height; f = face(e, False)       # top: baseline below by cap; middle: half; bottom: 0
            prims.append(("text", L, (e.dxf.insert.x, e.dxf.insert.y - h * {0: 1.0, 1: 0.5, 2: 0.0}[(ap - 1) // 3], h, e.plain_text().replace("\n", " "), e.dxf.get("rotation", 0), ha, f))); return
        warn.add(f"skipped {t}")
    for e in msp: emit(e)
    sh = Sheet(); sh.W, sh.H, sh.S, sh.prims, sh.lay, sh.warn = W, H, S, prims, lay, warn
    return sh

def _tx(sh, x, y): return x / sh.S, y / sh.S
def _esc(s): return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
def _lat(s): return s.encode("latin-1", "replace")

def pdf_page_stream(sh, ocg_names, font_names):
    """returns bytes of content stream; one OC block per DXF layer."""
    by = {}
    for p in sh.prims: by.setdefault(p[1], []).append(p)
    out = []
    for L in sorted(by, key=lambda l: (ORDER.index(category(l)), l)):
        lw, lt = sh.lay.get(L, (0.25, "Continuous")); d = dash_for(lt)
        cur = lw; out.append(f"/OC /{ocg_names[L]} BDC\n0 G 0 g {lw * PT:.3f} w 0 J 1 j " + (f"[{' '.join(f'{x * PT:.2f}' for x in d)}] 0 d" if d else "[] 0 d") + "\n")
        for p in by[L]:
            if p[0] in ("poly", "circle") and abs(p[-1] - cur) > 1e-6:
                out.append(f"{p[-1] * PT:.3f} w\n"); cur = p[-1]
            if p[0] == "poly":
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
                x, y, h, s, rot, ha, path = p[2]; fs = h / sh.S / SK.cap(path) * PT; font = font_names[path]
                w = SK.width(s, path, fs); dx = {0: 0, 1: -w / 2, 2: -w}.get(ha, 0)
                a = math.radians(rot); c, sn = math.cos(a), math.sin(a); X, Y = x / sh.S * PT, y / sh.S * PT
                out.append(f"q 0 g 0 G 0 w BT /{font} {fs:.2f} Tf 0 Tr {c:.4f} {sn:.4f} {-sn:.4f} {c:.4f} {X + dx * c:.2f} {Y + dx * sn:.2f} Tm ({_esc(s)}) Tj ET Q\n")
        out.append("EMC\n")
    return "".join(out).encode("latin-1", "replace")

def embed_font(pdf, path, chars):
    """EMBED a subset TrueType so every viewer (Acrobat, Affinity, Canva, browsers) draws the glyphs itself: no base-14 substitution.
    Simple TrueType font, WinAnsi, chars 32-255 widths from hmtx."""
    from fontTools import subset, ttLib
    import io
    psname = (ttLib.TTFont(path)["name"].getDebugName(6) or os.path.splitext(os.path.basename(path))[0]).replace(" ", ""); opt = subset.Options(); opt.notdef_outline = True; opt.layout_features = []; opt.name_IDs = [1, 2, 3, 4, 6]; opt.glyph_names = False
    cps = sorted({ord(c.encode("latin-1", "replace").decode("latin-1")) for c in chars} | set(range(32, 127)))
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
    used = {}
    for sh in sheets:
        for p in sh.prims:
            if p[0] == "text": used.setdefault(p[2][6], set()).update(p[2][3])
    fnames = {path: f"F{i}" for i, path in enumerate(sorted(used), 1)}
    fonts = {path: embed_font(pdf, path, used[path]) for path in fnames}
    for sh in sheets:
        pdf.add_blank_page(page_size=(float(sh.W) * PT, float(sh.H) * PT)); pg = pdf.pages[-1]
        props = Dictionary({f"/{names[L]}": ocgs[L] for L in {p[1] for p in sh.prims}})
        page_fonts = {f"/{fnames[p[2][6]]}": fonts[p[2][6]] for p in sh.prims if p[0] == "text"}
        pg.Resources = Dictionary(Font=Dictionary(page_fonts), Properties=props)
        pg.Contents = pdf.make_stream(pdf_page_stream(sh, names, fnames))
    order = Array()
    for c in reversed(ORDER):          # layer panel lists the top-most layer first
        sub = [ocgs[L] for L in allL if category(L) == c]
        if sub: order.append(Array([String(c)] + sub))
    pdf.Root.OCProperties = Dictionary(OCGs=Array(list(ocgs.values())), D=Dictionary(Order=order, ON=Array(list(ocgs.values())), BaseState=Name.ON))
    with pdf.open_metadata() as m:
        m["dc:title"] = title or "Gambar kerja"; m["dc:creator"] = [author or "3body-labs 3body-drafter"]
    pdf.docinfo["/Title"] = title or "Gambar kerja"; pdf.docinfo["/Subject"] = subject or "DRAFT - not verified by engineer"
    pdf.save(out)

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
            lw, lt = sh.lay.get(L, (0.25, "Continuous")); d = dash_for(lt)
            o.append(f'<g id="{L}" inkscape:label="{L}" fill="none" stroke="#000" stroke-width="{lw}" stroke-linecap="butt" stroke-linejoin="round"' + (f' stroke-dasharray="{" ".join(map(str, d))}"' if d else "") + ">")
            for p in by[L]:
                if p[0] == "poly": o.append('<path' + (f' stroke-width="{p[4]}"' if abs(p[4] - lw) > 1e-6 else "") + ' d="M' + " L".join(P(*q) for q in p[2]) + ("Z" if p[3] else "") + '"/>')
                elif p[0] == "circle": o.append(f'<circle' + (f' stroke-width="{p[3]}"' if abs(p[3] - lw) > 1e-6 else "") + f' cx="{f(p[2][0] / sh.S)}" cy="{f(sh.H - p[2][1] / sh.S)}" r="{f(p[2][2] / sh.S)}"/>')
                elif p[0] == "fill": o.append('<path fill="#000" stroke="none" fill-rule="evenodd" d="' + " ".join("M" + " L".join(P(*q) for q in sp) + "Z" for sp in p[2]) + '"/>')
                elif p[0] == "text":
                    x, y, h, s, rot, ha, path = p[2]; fs = h / sh.S / SK.cap(path); bold = SK.is_bold(path); anc = {0: "start", 1: "middle", 2: "end"}.get(ha, "start")
                    tr = f' transform="rotate({-rot} {P(x, y).replace(",", " ")})"' if abs(rot) > 0.5 else ""
                    s2 = s.replace("&", "&amp;").replace("<", "&lt;")
                    o.append(f'<text x="{f(x / sh.S)}" y="{f(sh.H - y / sh.S)}" font-size="{f(fs)}" text-anchor="{anc}" fill="#000" stroke="none" font-family="{SK.family(path)}, sans-serif"' + (' font-weight="bold"' if bold else "") + f'{tr}>{s2}</text>')
            o.append("</g>")
        o.append("</g>")
    o.append("</svg>"); open(out, "w", encoding="utf-8").write("\n".join(o))

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--svg":
        sh = load(a[1]); out = a[2] if len(a) > 2 else os.path.splitext(a[1])[0] + ".svg"; write_svg(out, sh); print(out, sorted(sh.warn))
    else:
        shs = [load(p) for p in a[1:]]; write_pdf(a[0], shs); print(a[0], len(shs), "pages;", sorted({w for s in shs for w in s.warn}))
