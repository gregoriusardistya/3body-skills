"""Keep the skill general: fail when SKILL.md or references/ hold machine paths or project words.
Usage: python scripts/skill_lint.py [--deny WORD ...]   (project words are passed in, never stored here)
Exit 0 = PASS, 1 = hits printed."""
import argparse, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
GENERIC = [
    (r"\b[A-Za-z]:[\\/][^\s`'\"]+", "machine path"),
    (r"/(?:Users|home)/[^\s`'\"]+", "machine path"),
    (r"\b\d{10}\b", "personal id number"),
]


def files():
    yield ROOT / "SKILL.md"
    yield from sorted((ROOT / "references").glob("*.md"))
    yield from sorted((ROOT / "references").glob("*.json"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deny", nargs="*", default=[], help="project words that must not appear")
    a = ap.parse_args()
    pats = [(re.compile(p), why) for p, why in GENERIC]
    pats += [(re.compile(r"\b" + re.escape(w) + r"\b", re.I), "project word '%s'" % w) for w in a.deny]
    hits = 0
    for f in files():
        for n, line in enumerate(f.read_text(encoding="utf8").splitlines(), 1):
            for rx, why in pats:
                m = rx.search(line)
                if m:
                    hits += 1
                    print("%s:%d %s: %s" % (f.relative_to(ROOT), n, why, m.group(0)[:60]))
    print("PASS" if hits == 0 else "FAIL (%d)" % hits)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
