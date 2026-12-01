"""Tidy Rhino's PDF: a real dash style on one layer (Rhino writes dashed linetypes as loose pieces) and no
stroke thinner than standard.json lineweights.floor_mm.

Run after drawkit.layout_pdf, outside Rhino:
    uv run --with pikepdf python pdf_dash.py <sheet.pdf>
Dash lengths in paper mm come from standard.json section_lines.hidden_dash_mm.
"""
import argparse
import json
import math
from pathlib import Path

STANDARD = Path(__file__).resolve().parents[2] / "3body-drafter" / "references" / "standard.json"


def dash_layer(path, layer, dash_mm):
    """Dash every stroke inside the optional-content blocks named `layer`; returns how many blocks."""
    import pikepdf                                                  # here, so --help works without it

    blocks = 0
    with pikepdf.open(path, allow_overwriting_input=True) as pdf:
        for page in pdf.pages:
            props = page.obj.Resources.get("/Properties", {})
            wanted = {str(k) for k, v in props.items() if str(v.get("/Name", "")) == layer}
            out, scale, saved, marked = [], 1.0, [], []
            for operands, operator in pikepdf.parse_content_stream(page):
                op = str(operator)
                inside = any(marked)
                if op == "q":
                    saved.append(scale)
                elif op == "Q":
                    scale = saved.pop()
                elif op == "cm":
                    a, b, c, d = (float(v) for v in operands[:4])
                    scale *= abs(a * d - b * c) ** 0.5
                elif op == "d" and inside:
                    continue                                        # Rhino's own "solid"
                elif op in ("BDC", "BMC"):
                    marked.append(str(operands[-1]) in wanted)
                elif op == "EMC" and marked.pop() and not any(marked):
                    out.append(([pikepdf.Array([]), 0], pikepdf.Operator("d")))
                out.append((operands, operator))
                if op == "BDC" and marked[-1] and not inside:
                    blocks += 1
                    dashes = pikepdf.Array([round(v * 72 / 25.4 / scale, 4) for v in dash_mm])
                    out.append(([dashes, 0], pikepdf.Operator("d")))
            page.obj.Contents = pdf.make_stream(pikepdf.unparse_content_stream(out))
        pdf.save(path)
    return blocks


def _strokes(pdf, page):
    """(operands, operator, effective stroke width in mm, user-space scale) of a page; width on strokes only."""
    import pikepdf

    states = page.obj.Resources.get("/ExtGState", {})
    width, scale, saved = 1.0, 1.0, []
    for operands, operator in pikepdf.parse_content_stream(page):
        op = str(operator)
        if op == "q":
            saved.append((width, scale))
        elif op == "Q":
            width, scale = saved.pop()
        elif op == "cm":
            a, b, c, d = (float(v) for v in operands[:4])
            scale *= abs(a * d - b * c) ** 0.5
        elif op == "w":
            width = float(operands[0])
        elif op == "gs" and "/LW" in states.get(str(operands[0]), {}):
            width = float(states[str(operands[0])]["/LW"])
        yield operands, operator, width * scale * 25.4 / 72 if op in ("S", "s", "B", "B*", "b", "b*") else None, scale


def stroke_widths_mm(path):
    import pikepdf

    with pikepdf.open(path) as pdf:
        return [mm for page in pdf.pages for *_, mm, _s in _strokes(pdf, page) if mm is not None]


def floor_strokes(path, floor_mm):
    """Widen every stroke thinner than floor_mm (Rhino prints hatch dots as hairlines); returns how many."""
    import pikepdf

    raised = 0
    with pikepdf.open(path, allow_overwriting_input=True) as pdf:
        for page in pdf.pages:
            out, start = [], None                           # start: where the open path begins in `out`
            for operands, operator, mm, scale in _strokes(pdf, page):
                op = str(operator)
                if op in ("m", "re") and start is None:
                    start = len(out)
                if mm is not None and mm < floor_mm:  # "w" may not sit inside a path: go before it
                    points = math.ceil(floor_mm * 72 / 25.4 / scale * 1e5) / 1e5
                    out.insert(len(out) if start is None else start, ([points], pikepdf.Operator("w")))
                    raised += 1
                out.append((operands, operator))
                if op in ("S", "s", "f", "F", "f*", "B", "B*", "b", "b*", "n"):
                    start = None
            page.obj.Contents = pdf.make_stream(pikepdf.unparse_content_stream(out))
        pdf.save(path)
    return raised


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pdf")
    parser.add_argument("--layer", default="hidden")
    args = parser.parse_args()
    rules = json.loads(STANDARD.read_text(encoding="utf-8"))
    dash, floor = rules["section_lines"]["hidden_dash_mm"], rules["lineweights"]["floor_mm"]
    found = dash_layer(args.pdf, args.layer, dash)
    raised = floor_strokes(args.pdf, floor)
    widths = stroke_widths_mm(args.pdf)
    ok = found > 0 and min(widths, default=0) >= floor
    print(json.dumps({"ok": ok, "layer": args.layer, "blocks": found, "dash_mm": dash, "raised": raised,
                      "min_mm": round(min(widths, default=0), 3), "max_mm": round(max(widths, default=0), 3)}))
    raise SystemExit(0 if ok else 1)
