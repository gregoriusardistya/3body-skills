"""affinity_job.py - turn a drafter handoff.json into an Affinity job: staged files + the script to execute.

    py -3 affinity_job.py --handoff sheet.handoff.json [--spec spec.json] [--stage DIR] [--force] [--dry-run]

Everything comes from handoff.json (written by the drafter next to the PDF): the PDF, the template and its
frame layer, the view window (drawing_bbox_mm), the callout anchors and texts. The job refuses a handoff that
fails handoff.check. Affinity's script sandbox reads and writes the Desktop only, so the template copy, the
PDF and job.js go to <stage>/<view>/ (default Desktop/3body-affinity). Run job.js with the Affinity MCP.
JSON on stdout; exit 2 with the faults or a question."""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "3body-rhino-gh/scripts"))
import handoff  # noqa: E402


SCRIPT = Path(__file__).with_name("affinity_place.js")
NOTE_GAP_MM = 22                       # a head and three body lines at the ISO text floor
FONT = {"head": "Bahnschrift-SemiBold", "body": "Garamond-Italic"}      # PostScript names, owner's fonts
COLUMN_GAP_MM = 12                     # callout column sits this far right of the drawing window


def plan(h, stage, requested=()):
    """(JOB dict, [(source, staged path)]); ValueError carries the faults."""
    faults = handoff.check(h, requested)
    if faults:
        raise ValueError("; ".join(faults))
    notes = sorted(({"at": c["anchor_mm"], "head": c["text"], "text": []} for c in h["callouts"]),
                   key=lambda n: n["at"][1])                    # same order as anchors: no crossings
    for above, below in zip(notes, notes[1:]):
        if below["at"][1] - above["at"][1] < NOTE_GAP_MM:
            raise ValueError(f"notes '{above['head']}' and '{below['head']}' are closer than "
                             f"{NOTE_GAP_MM} mm vertically. Move one anchor.")
    x0, y0, x1, y1 = h["drawing_bbox_mm"]
    pdf, name = Path(h["pdf"]), h["view"]
    job = {"folder": name, "document": name + ".af", "drawing": pdf.name, "column_mm": x1 + COLUMN_GAP_MM,
           "clip_mm": [x0, y0, x1 - x0, y1 - y0], "font": FONT, "notes": notes, "shift_mm": [0, 0],
           "keep_layers": [h["assets"]["frame"]]}
    return job, [(Path(h["assets"]["template"]), stage / name / job["document"]), (pdf, stage / name / pdf.name)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--handoff", required=True, help="handoff.json from the drafter")
    ap.add_argument("--spec", help="spec JSON naming the extras the owner asked for")
    ap.add_argument("--stage", type=Path, default=Path.home() / "Desktop/3body-affinity")
    ap.add_argument("--force", action="store_true", help="replace an already staged document")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    try:
        load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
        job, copies = plan(load(args.handoff), args.stage, load(args.spec).get("extras", []) if args.spec else ())
        if copies[0][1].exists() and not args.force:
            raise ValueError(f"{copies[0][1]} exists and may hold your edits. Replace it (--force)?")
    except OSError as e:
        ap.error(f"cannot read input: {e}")
    except ValueError as e:
        print(json.dumps({"ok": False, "question": str(e)}, ensure_ascii=False))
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
