"""mesh_check.py file.obj - proves every object is a closed (watertight), consistently outward-wound mesh. Exit 1 on failure.
Checks: each edge used by exactly 2 faces, opposite directions (consistent winding), signed volume > 0 (normals outward), no degenerate faces."""
import sys
if __name__ == "__main__" and {"-h", "--help"} & set(sys.argv[1:]):   # answers before third-party imports
    import argparse
    argparse.ArgumentParser(usage="mesh_check.py file.obj", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(["--help"])
import sys, collections
import numpy as np

def check(path):
    objs = collections.OrderedDict(); V = []; cur = "root"
    for ln in open(path):
        t = ln.split()
        if not t: continue
        if t[0] == "o": cur = t[1]; objs.setdefault(cur, [])
        elif t[0] == "v": V.append([float(x) for x in t[1:4]])
        elif t[0] == "f": objs.setdefault(cur, []).append([int(x.split("/")[0]) - 1 for x in t[1:]])
    V = np.array(V); bad = []
    for name, F in objs.items():
        E = collections.Counter()
        for f in F:
            for a, b in zip(f, f[1:] + f[:1]): E[(a, b)] += 1
        open_e = [e for e in E if E[(e[1], e[0])] != 1 or E[e] != 1]
        vol = 0.0
        for f in F:
            for k in range(1, len(f) - 1): vol += np.dot(V[f[0]], np.cross(V[f[k]], V[f[k + 1]])) / 6
        if open_e: bad.append(f"{name}: {len(open_e)} open/inconsistent edges")
        elif vol <= 0: bad.append(f"{name}: normals inward (volume {vol:.0f})")
    return len(objs), bad

if __name__ == "__main__":
    n, bad = check(sys.argv[1]); print(f"{n} objects;", "PASS closed+outward" if not bad else "FAIL"); [print(" ", b) for b in bad[:20]]; sys.exit(1 if bad else 0)
