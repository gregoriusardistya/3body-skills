"""sheetset.py out.pdf a.pdf b.pdf ... - merge sheets into ONE multi-page PDF (page sizes kept, so A0 + A2 may mix). Deliver one sheet-set PDF, not one PDF per sheet."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="sheetset.py out.pdf a.pdf [b.pdf ...]", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import sys
from pypdf import PdfWriter
w = PdfWriter()
for p in sys.argv[2:]: w.append(p)
w.write(sys.argv[1]); print(sys.argv[1], len(w.pages), "pages")
