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
sys.path.insert(0, str(Path(__file__).resolve().parent))
import handoff  # noqa: E402
import affinity_layout as layout  # noqa: E402


SCRIPT = Path(__file__).with_name("affinity_place.js")
PANEL_PAD_MM = 3.5                      # panel frame margin around its drawing box
PANEL_TITLE_MM = 8                    # panel title strip under the box
FONT = {"head": "Bahnschrift-SemiBold", "body": "Garamond-Italic"}      # PostScript names, owner's fonts


def plan(h, stage, requested=(), title_bar=False):
    """(JOB dict, [(source, staged path)]); ValueError carries the faults. Handoff y is up; the job is y down."""
    faults = handoff.check(h, requested)
    if faults:
        raise ValueError("; ".join(faults))
    height = h["sheet_mm"][1]
    flip = lambda x0, y0, x1, y1: [x0, height - y1, x1, height - y0]
    box = flip(*h["drawing_bbox_mm"])
    panels = [flip(*p["bbox_mm"]) for p in h["panels"]]
    anchors = [(c["text"], (c["anchor_mm"][0], height - c["anchor_mm"][1])) for c in h["callouts"]]
    # A panel's marker is one more anchor (its letter): the same short orthogonal leader, no diagonal across the drawing.
    marks = [(p["tag"], (p["anchor_mm"][0], height - p["anchor_mm"][1])) for p in h["panels"] if p.get("anchor_mm")]
    # A panel's frame and title strip lie outside its drawing box: keep notes and leaders clear of them.
    placed = layout.layout(anchors + marks, box, [[p[0] - PANEL_PAD_MM, p[1] - PANEL_PAD_MM, p[2] + PANEL_PAD_MM,
                                           p[3] + PANEL_PAD_MM + PANEL_TITLE_MM] for p in panels])
    letters = {t for t, _ in marks}
    for number, note in enumerate((n for n in placed["notes"] if n["head"] not in letters), 1):
        note["label"] = f"{number:02d}  {note['head']}"
    for note in placed["notes"]:
        note.setdefault("label", note["head"])
    pdf, name = Path(h["pdf"]), h["view"]
    windows = [box] + panels                              # the view window and every detail panel stay visible
    job = {"folder": name, "document": name + ".af", "drawing": pdf.name, "column_mm": placed["column_mm"],
           "clip_mm": [[w[0], w[1], w[2] - w[0], w[3] - w[1]] for w in windows], "font": FONT,
           "head_mm": placed["head_mm"], "notes": placed["notes"], "shift_mm": [0, 0],
           "keep_layers": [h["assets"]["frame"]], "title_bar": bool(title_bar),
           "report": placed["report"]}
    return job, [(Path(h["assets"]["template"]), stage / name / job["document"]), (pdf, stage / name / pdf.name)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--handoff", required=True, help="handoff.json from the drafter")
    ap.add_argument("--template", help="template .af to copy, when the handoff path is stale")
    ap.add_argument("--name", help="sheet name for the staged folder and the exports (default: the view)")
    ap.add_argument("--spec", help="spec JSON naming the extras the owner asked for")
    ap.add_argument("--stage", type=Path, default=Path.home() / "Desktop/3body-affinity")
    ap.add_argument("--force", action="store_true", help="replace an already staged document")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    try:
        load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
        h = load(args.handoff)
        h["pdf"] = str(Path(args.handoff).resolve().parent / h["pdf"])      # the PDF sits next to the handoff
        h["assets"]["template"] = args.template or h["assets"]["template"]
        h["view"] = args.name or h["view"]
        spec = load(args.spec) if args.spec else {}
        job, copies = plan(h, args.stage, spec.get("extras", []), spec.get("title_bar", False))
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
                      "files": [str(t) for _, t in copies],
                      "long_leaders": job["report"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
