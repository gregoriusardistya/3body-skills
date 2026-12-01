"""Ratchet guard for the 3body-labs skills. Run: py -3 -B tests/check_skills.py
Fails (exit 1) on: name/folder mismatch, missing negative trigger, body over budget,
copied network footer, dangling relative paths, unknown hand-off targets, QGIS router drift,
scripts/INDEX.json drift, CLIs without a working --help, libraries that run code on import.
Budgets may only go down."""
import ast
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
BODY_BUDGET = 900          # words per SKILL.md
TOTAL_BUDGET = 5100        # words across all SKILL.md
EXTERNAL_MD = {"README.md", "LESSONS.md", "SKILL.md", "AGENTS.md", "PREFERENSI.md", "guide.md",
               "MEMORY.md", "PROJECT-STATE.md"}
PATH_RE = re.compile(r"(?<![\w/-])((?:[\w-]+/)?(?:references|scripts|examples|assets|evals|tests)/[\w./-]+\.(?:md|json|py|sh|yaml|txt))")
BARE_RE = re.compile(r"(?<![/\w-])([\w-]+\.(?:md|json|py))\b")
SKILL_RE = re.compile(r"\b(3body-[a-z-]+|1st-body-thinker)\b")
NOT_SKILLS = {"3body-labs"}
SCRIPT_EXT = {".py", ".mjs", ".js", ".sh"}
INDEX_KEYS = {"name", "kind", "purpose", "example"}
HELP_TIMEOUT = 20          # seconds


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    return meta, text[m.end():]


ID_STOP = set("dan yang untuk dari dengan atau tidak jangan pakai saat lewat serta bila harus ini itu ke di pada sebelum setelah".split())
ID_MAX = 0.03              # share of Indonesian stopwords allowed per file (plugin text is English)


def indonesian_share(text):
    words = re.findall(r"[a-zA-Z]+", re.sub(r"```.*?```", " ", text, flags=re.S))
    return (sum(w.lower() in ID_STOP for w in words) / len(words)) if words else 0.0


def language_errors(sdir, name, body):
    errs = []
    docs = [(sdir / "SKILL.md", body)] + [(p, p.read_text(encoding="utf-8")) for p in sorted((sdir / "references").glob("*.md"))]
    for p, t in docs:
        share = indonesian_share(t)
        if share > ID_MAX:
            errs.append(f"{name}: {p.name} is {share:.1%} Indonesian stopwords (> {ID_MAX:.0%}); plugin text must be English")
    return errs


def hygiene(name, sdir, text, folders):
    """Strict YAML frontmatter (other hosts reject what Claude tolerates), no runtime junk
    in the skill folder, and every $handle in agents/openai.yaml names a real skill."""
    errs = []
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    try:
        import yaml
        yaml.safe_load(m.group(1) if m else "")
    except ImportError:
        pass
    except Exception as e:
        errs.append(f"{name}: frontmatter is not valid YAML ({str(e).splitlines()[0]})")
    for p in sdir.rglob("*"):
        if p.suffix == ".pyc" or p.name == "__pycache__" or "AUDIT_REPORT" in p.name:
            errs.append(f"{name}: runtime/audit junk in skill folder: {p.relative_to(sdir)}")
    oa = sdir / "agents" / "openai.yaml"
    if oa.exists():
        for h in re.findall(r"\$([a-z0-9-]+)", oa.read_text(encoding="utf-8")):
            if h not in folders:
                errs.append(f"{name}: openai.yaml names unknown skill ${h}")
    return errs


def help_error(path):
    """A CLI passes when `--help` exits 0 and prints a usage line. Runs in a temp cwd so a
    script that ignores the flag cannot write into the skill folder."""
    runner = {".py": [sys.executable, "-B"], ".sh": ["bash"]}.get(path.suffix, ["node"])
    with tempfile.TemporaryDirectory() as cwd:
        try:
            r = subprocess.run(runner + [str(path), "--help"], cwd=cwd, capture_output=True, text=True,
                               errors="replace", timeout=HELP_TIMEOUT, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            return type(e).__name__
    if r.returncode != 0:
        return f"exit {r.returncode}: {(r.stderr.strip().splitlines() or [''])[-1][:120]}"
    return None if "usage" in r.stdout.lower() else "exit 0 but no usage text on stdout"


def import_calls(path):
    """Line numbers of statements a Python module runs on import (bare calls, loops, with)."""
    lines, todo = [], list(ast.parse(path.read_text(encoding="utf-8")).body)
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(n, (ast.For, ast.While, ast.With)) or (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)):
            lines.append(n.lineno)
        todo += [c for c in ast.iter_child_nodes(n) if isinstance(c, (ast.stmt, ast.excepthandler))]
    return sorted(lines)


def script_errors(name, sdir):
    scripts = sdir / "scripts"
    if not scripts.is_dir():
        return []
    index = scripts / "INDEX.json"
    errs, listed, entries = [], set(), []
    if not index.is_file():
        errs.append(f"{name}: scripts/INDEX.json is missing")
    else:
        try:
            data = json.loads(index.read_text(encoding="utf-8"))
        except ValueError:
            data = None
        if isinstance(data, list) and all(isinstance(e, dict) for e in data):
            entries = data
        else:
            errs.append(f"{name}: scripts/INDEX.json is not a JSON array of objects")
    for e in entries:
        entry = e.get("name")
        if set(e) != INDEX_KEYS or e.get("kind") not in ("cli", "library") or not all(isinstance(v, str) and v.strip() for v in e.values()):
            errs.append(f"{name}: INDEX entry {entry!r} needs exactly name, kind (cli|library), purpose, example")
            continue
        if entry in listed:
            errs.append(f"{name}: INDEX lists {entry} twice")
        listed.add(entry)
        path = scripts / entry
        if not path.is_file():
            errs.append(f"{name}: INDEX entry points to a missing file: scripts/{entry}")
        elif e["kind"] == "cli":
            why = help_error(path)
            if why:
                errs.append(f"{name}: CLI scripts/{entry} --help failed ({why})")
        elif path.suffix == ".py" and import_calls(path):
            errs.append(f"{name}: library scripts/{entry} runs code on import (lines {import_calls(path)})")
    present = {p.relative_to(scripts).as_posix() for p in scripts.rglob("*") if p.suffix in SCRIPT_EXT}
    errs += [f"{name}: script not listed in INDEX: scripts/{x}" for x in sorted(present - listed)]
    return errs


def main():
    errors, total = [], 0
    folders = {p.name for p in SKILLS.iterdir() if (p / "SKILL.md").exists()}
    for name in sorted(folders):
        sdir = SKILLS / name
        text = (sdir / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")
        meta, body = frontmatter(text)
        words = len(text.split())
        total += words
        if meta.get("name") != name:
            errors.append(f"{name}: frontmatter name {meta.get('name')!r} != folder")
        desc = meta.get("description", "")
        if "Do NOT" not in desc and "Jangan pakai" not in desc:
            errors.append(f"{name}: description has no negative trigger")
        if words > BODY_BUDGET:
            errors.append(f"{name}: {words} words > budget {BODY_BUDGET}")
        if "3BODY LABS skill network" in body:
            errors.append(f"{name}: copied network footer (belongs in README.md)")
        for rel in set(PATH_RE.findall(body)):
            head = rel.split("/", 1)[0]
            base = SKILLS if head in folders else sdir
            if not (base / rel).exists():
                errors.append(f"{name}: missing path {rel}")
        all_files = {p.name for p in sdir.rglob("*") if p.is_file()}
        for bare in set(BARE_RE.findall(body)):
            if bare in EXTERNAL_MD or bare.startswith(("structure_brief", "spec", "estimate", "reconciliation", "set", "f.")):
                continue
            if bare not in all_files:
                errors.append(f"{name}: unresolved file name {bare}")
        for target in set(SKILL_RE.findall(body + desc)) - NOT_SKILLS:
            if target not in folders:
                errors.append(f"{name}: hand-off to unknown skill {target}")
        errors += hygiene(name, sdir, text, folders)
        errors += language_errors(sdir, name, body)
        errors += script_errors(name, sdir)
    qidx = SKILLS / "3body-peta" / "references" / "qgis" / "INDEX.md"
    if qidx.exists():
        listed = set(re.findall(r"\| ([a-z0-9-]+) \|\n", qidx.read_text(encoding="utf-8")))
        present = {p.parent.name for p in qidx.parent.glob("*/guide.md")}
        if listed != present:
            errors.append(f"qgis INDEX drift: listed-only {sorted(listed - present)}, unlisted {sorted(present - listed)}")
    if total > TOTAL_BUDGET:
        errors.append(f"total {total} words > budget {TOTAL_BUDGET}")
    for e in errors:
        print("FAIL", e)
    print(f"{len(folders)} skills, {total} words, {len(errors)} failures")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
