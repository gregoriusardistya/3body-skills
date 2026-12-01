"""R1: Rhino's PDF cuts dashed lines into pieces, so pdf_dash writes a real dash style on the hidden layer.
Run: uv run --with pytest --with pikepdf pytest -q tests/test_pdf_dash.py"""
import importlib
import sys
from pathlib import Path

import pikepdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-rhino-gh" / "scripts"))


def test_hidden_layer_gets_one_dash_style_and_other_layers_stay_solid(tmp_path):
    pdf = pikepdf.new()
    page = pdf.add_blank_page(page_size=(200, 200))
    groups = {n: pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=n)) for n in ("hidden", "cut")}
    page.obj.Resources = pikepdf.Dictionary(Properties=pikepdf.Dictionary(H=groups["hidden"], C=groups["cut"]))
    page.obj.Contents = pdf.make_stream(b"q 2 0 0 2 0 0 cm /OC /H BDC [] 0 d 0 0 m 9 9 l S EMC "
                                        b"/OC /C BDC 0 0 m 5 5 l S EMC Q")
    path = tmp_path / "a.pdf"
    pdf.save(path)
    dash = importlib.import_module("pdf_dash")
    assert dash.dash_layer(path, "hidden", [2.0, 1.0]) == 1
    with pikepdf.open(path) as done:
        ops = [(str(o), list(a)) for a, o in pikepdf.parse_content_stream(done.pages[0])]
    names = [o for o, _ in ops]
    dashes = [[round(float(v), 3) for v in a[0]] for o, a in ops if o == "d"]
    half = [round(v * 72 / 25.4 / 2, 3) for v in (2.0, 1.0)]       # points under the 2x page transform
    assert dashes == [half, []]                                      # dash on, then reset before EMC
    assert names.index("d") < names.index("S") < names.index("EMC") and names.count("S") == 2
