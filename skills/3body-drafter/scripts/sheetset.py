"""sheetset.py out.pdf a.pdf b.pdf ... [--allow-mixed] - merge sheets into ONE multi-page PDF. Enforces same paper size per set."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="sheetset.py out.pdf a.pdf [b.pdf ...] [--allow-mixed]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import argparse
from pypdf import PdfReader, PdfWriter

def merge(out_pdf, inputs, allow_mixed=False):
    w = PdfWriter(); sizes = set()
    for p in inputs:
        r = PdfReader(p)
        for pg in r.pages:
            sizes.add((round(float(pg.mediabox.width) / 72 * 25.4), round(float(pg.mediabox.height) / 72 * 25.4)))
            w.add_page(pg)
    if not allow_mixed and len(sizes) > 1:
        raise ValueError(f"mixed paper sizes in sheet set: {sorted(sizes)} (pass --allow-mixed to override)")
    w.write(out_pdf)
    return len(w.pages), sorted(sizes)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_pdf"); ap.add_argument("inputs", nargs="+"); ap.add_argument("--allow-mixed", action="store_true")
    args = ap.parse_args()
    try:
        n, sz = merge(args.out_pdf, args.inputs, allow_mixed=args.allow_mixed)
        print(args.out_pdf, n, "pages", sz)
    except ValueError as e:
        print("FAIL:", e, file=sys.stderr); sys.exit(1)
