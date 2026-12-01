"""pat_check.py file.pat - strict validator for AutoCAD-style hatch pattern files (the v1 file was reported corrupt). Exit 1 on failure.
Also importable: parse(path) -> {name: (desc, [lines])} so user-supplied .pat files can be read into the library."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="pat_check.py file.pat", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import sys, re, math
def parse(path):
    raw = open(path, "rb").read(); errs = []
    try: txt = raw.decode("ascii")
    except UnicodeDecodeError: errs.append("non-ASCII bytes (CAD readers choke on them)"); txt = raw.decode("latin-1")
    if b"\r\n" not in raw: errs.append("not CRLF line endings")
    elif re.search(rb"[^\r]\n", raw): errs.append("mixed line endings")
    if not raw.endswith(b"\r\n"): errs.append("file does not end with a line break")
    pats = {}; cur = None
    for k, ln in enumerate(txt.replace("\r\n", "\n").split("\n"), 1):
        if not ln.strip() or ln.startswith(";"): continue
        if ln.startswith("*"):
            m = re.match(r"\*([A-Za-z0-9_$\-]{1,31})(?:,(.*))?$", ln)
            if not m: errs.append(f"line {k}: bad name line '{ln[:40]}'"); cur = None; continue
            if ";" in (m.group(2) or ""): errs.append(f"line {k}: ';' in description starts a comment")
            cur = m.group(1); pats[cur] = (m.group(2) or "", []); continue
        if cur is None: errs.append(f"line {k}: definition before any *NAME"); continue
        try: v = [float(x) for x in ln.split(",")]
        except ValueError: errs.append(f"line {k}: non-numeric field"); continue
        if len(v) < 5: errs.append(f"line {k}: needs angle,x,y,dx,dy[,dashes]"); continue
        if not all(math.isfinite(x) for x in v): errs.append(f"line {k}: non-finite number")
        if len(v) > 5 and sum(abs(x) for x in v[5:]) <= 0: errs.append(f"line {k}: dash sum 0")
        if v[3] == 0 and v[4] == 0: errs.append(f"line {k}: dx and dy both 0 (infinite pattern)")
        pats[cur][1].append(v)
    for n, (_, ls) in pats.items():
        if not ls: errs.append(f"pattern {n}: no definition lines")
    return pats, errs
if __name__ == "__main__":
    p, e = parse(sys.argv[1]); print("PASS" if not e else "FAIL", len(p), "patterns:", ", ".join(p)); [print("  ", x) for x in e]; sys.exit(1 if e else 0)
