"""Ratchet: skills/ and agents/ must not hold the owner's paths, project names or name.
Counts per file may only go down (tests/portability_baseline.json). Lower the baseline with:
    python tests/test_portability.py --update"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = Path(__file__).with_name("portability_baseline.json")
TEXT = {".py", ".md", ".json", ".sh", ".mjs", ".txt", ".yml", ".yaml", ".js", ".html"}
WORDS = re.compile(r"(?<![A-Za-z])P:[/\\]|C:\\Users|\bgereja|SPA 5|\bmeru|Celah Cahaya|Bilah Lipatan|Mawar Segitiga|Gregorius",
                   re.I)
KAT = re.compile(r"\bKAT\b")  # upper case only: "kat" is a normal word part
# Areas that must be clean now (R8a); the others are cleaned in R8b.
CLEAN = ("skills/3body-drafter/", "skills/3body-faraday/", "skills/3body-peta/",
         "skills/3body-thinker/", "agents/analyst.md")
SKIP = ("skills/3body-drafter/references/standard.json",)


def scan():
    counts = {}
    for top in ("skills", "agents"):
        for p in sorted((ROOT / top).rglob("*")):
            if not p.is_file() or p.suffix.lower() not in TEXT or "__pycache__" in p.parts:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            n = len(WORDS.findall(text)) + len(KAT.findall(text))
            if n:
                counts[p.relative_to(ROOT).as_posix()] = n
    return counts


def test_no_new_or_higher_counts():
    base, now = json.loads(BASELINE.read_text(encoding="utf-8")), scan()
    worse = {f: (base.get(f, 0), n) for f, n in now.items() if n > base.get(f, 0)}
    assert not worse, f"owner bias grew or appeared (baseline, now): {worse}"


def test_clean_areas_have_zero_hits():
    dirty = {f: n for f, n in scan().items() if f.startswith(CLEAN) and f not in SKIP}
    assert not dirty, f"must be 0 hits: {dirty}"


if __name__ == "__main__" and "--update" in sys.argv:
    old = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else None
    now = scan()
    if old is not None and any(n > old.get(f, 0) for f, n in now.items()):
        sys.exit("refused: counts may only go down")
    BASELINE.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(len(now), "files,", sum(now.values()), "hits")
