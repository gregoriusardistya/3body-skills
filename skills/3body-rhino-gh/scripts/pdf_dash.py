"""Give one PDF layer a real dash style (Rhino writes dashed linetypes as loose pieces).

Run after drawkit.layout_pdf, outside Rhino:
    uv run --with pikepdf python pdf_dash.py <sheet.pdf>
Dash lengths in paper mm come from standard.json section_lines.hidden_dash_mm.
"""
import argparse
import json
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pdf")
    parser.add_argument("--layer", default="hidden")
    args = parser.parse_args()
    dash = json.loads(STANDARD.read_text(encoding="utf-8"))["section_lines"]["hidden_dash_mm"]
    found = dash_layer(args.pdf, args.layer, dash)
    print(json.dumps({"ok": found > 0, "layer": args.layer, "blocks": found, "dash_mm": dash}))
    raise SystemExit(0 if found else 1)
