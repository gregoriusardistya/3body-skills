"""affinity_job.py - turn spec["presentation"] into an Affinity job: staged files + the script to execute.

    py -3 affinity_job.py --spec spec.json [--stage DIR] [--force] [--dry-run]

Affinity's script sandbox reads and writes the Desktop only, so the template copy, the Rhino PDF and
job.js go to <stage>/<name>/ (default Desktop/3body-affinity). Run job.js with the Affinity MCP.
presentation: name, drawing (Rhino vector PDF), clip_mm [x, y, w, h] (the view window on the drawing
page), column_mm, font {head, body} as PostScript names of installed fonts,
notes [{at: [x_mm, y_mm] on the drawing page, head, text: [lines]}],
optional shift_mm [dx, dy], shades [[x, y, w, h] mm], keep_layers (template layers that stay).
JSON on stdout; exit 2 with a question."""
import argparse
import json
import shutil
import sys
from pathlib import Path

import assets_intake

SCRIPT = Path(__file__).with_name("affinity_place.js")
NOTE_GAP_MM = 22                       # a head and three body lines at the ISO text floor
NEEDED = ("name", "drawing", "clip_mm", "column_mm", "font", "notes")


def plan(spec, stage):
    """(JOB dict, [(source, staged path)]); ValueError carries the question."""
    found = assets_intake.index(spec, ["template"])
    pres = spec.get("presentation") or {}
    missing = [k for k in NEEDED if not pres.get(k)]
    if missing:
        raise ValueError(f"spec presentation lacks {', '.join(missing)}. What should they be?")
    if not found["template"]:
        raise ValueError("No single template. Which file under assets.root is assets.template?")
    drawing = Path(pres["drawing"])
    if drawing.suffix.lower() != ".pdf" or not drawing.is_file():
        raise ValueError(f"presentation.drawing {drawing} is not a PDF file. Which Rhino PDF?")
    notes = sorted(pres["notes"], key=lambda n: n["at"][1])      # same order as anchors: no crossings
    for above, below in zip(notes, notes[1:]):
        if below["at"][1] - above["at"][1] < NOTE_GAP_MM:
            raise ValueError(f"notes '{above['head']}' and '{below['head']}' are closer than "
                             f"{NOTE_GAP_MM} mm vertically. Move one anchor.")
    name = pres["name"]
    folder = stage / name
    job = {"folder": name, "document": name + ".af", "drawing": drawing.name, "column_mm": pres["column_mm"],
           "clip_mm": pres["clip_mm"],
           "font": pres["font"], "notes": notes, "shift_mm": pres.get("shift_mm", [0, 0]),
           "shades": pres.get("shades", []), "keep_layers": pres.get("keep_layers", ["Kop"])}
    return job, [(Path(found["template"]), folder / job["document"]), (drawing, folder / drawing.name)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spec", required=True, help="drawing spec JSON")
    ap.add_argument("--stage", type=Path, default=Path.home() / "Desktop/3body-affinity")
    ap.add_argument("--force", action="store_true", help="replace an already staged document")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    try:
        job, copies = plan(json.loads(Path(args.spec).read_text(encoding="utf-8")), args.stage)
        if copies[0][1].exists() and not args.force:
            raise ValueError(f"{copies[0][1]} exists and may hold your edits. Replace it (--force)?")
    except OSError as e:
        ap.error(f"cannot read --spec: {e}")
    except ValueError as e:
        print(json.dumps({"ok": False, "question": str(e)}))
        return 2
    script = copies[0][1].with_name("job.js")
    if not args.dry_run:
        script.parent.mkdir(parents=True, exist_ok=True)
        for source, target in copies:
            shutil.copyfile(source, target)
        script.write_text(f"const JOB = {json.dumps(job)};\n" + SCRIPT.read_text(encoding="utf-8"),
                          encoding="utf-8")
    print(json.dumps({"ok": True, "dry_run": args.dry_run, "script": str(script),
                      "files": [str(t) for _, t in copies]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
