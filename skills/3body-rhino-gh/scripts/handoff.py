"""handoff.json: what the drafter tells Affinity (R3). Every element is a Rhino object; Affinity only arranges.

    py -3 handoff.py build ANCHORS.json --pdf sheet.pdf --spec spec.json [-o out.json]
    py -3 handoff.py check handoff.json [--spec spec.json]      exit 1 and a list of faults, else 0
Schema: references/handoff.schema.json. spec: assets {root, template, frame}, extras (default []).
Extras (entourage, trees, textures, context) are legal only when the spec names them."""
import argparse
import json
import sys
from pathlib import Path

ELEMENTS = ("panels", "callouts", "zones")


def build(anchors, pdf, spec, materials=None, raster=None):
    """The handoff dict from notate's <out>.anchors.json."""
    assets = spec.get("assets", {})
    known = sorted(materials if materials is not None else {a["material"] for a in anchors["anchors"] if a.get("material")}
                   | {z["material"] for z in anchors.get("zones", [])})
    ground = anchors.get("ground")
    out = {"version": 1, "view": anchors["view"], "sheet_mm": anchors["sheet_mm"], "scale": anchors["scale"],
            "view_type": anchors.get("view_type", "section"), "pdf": str(pdf), "drawing_bbox_mm": anchors["bbox_mm"], "materials": known,
            "panels": [{"source": "rhino", "rhino_id": p["id"], "bbox_mm": p["box"], "scale": p["scale"],
                        "tag": p["tag"], **({"anchor_mm": p["anchor_mm"]} if p.get("anchor_mm") else {})}
                       for p in anchors.get("panels", [])],
            "callouts": [{"source": "rhino", "rhino_id": a["id"], "layer": a["layer"], "material": a["material"],
                          "anchor_mm": a["point_mm"], "text": a["text"]} for a in anchors["anchors"]],
            "zones": [{"source": "rhino", "rhino_id": z["id"], "material": z["material"],
                       "outline_mm": z["outline_mm"]} for z in anchors.get("zones", [])],
            "ground_line": ground and {"source": "rhino", "rhino_id": ground["id"], "points_mm": ground["points_mm"]},
            "assets": {k: assets.get(k) for k in ("root", "template", "frame")},
            "rhino_hatches": anchors.get("hatches", 0), "panels_expected": anchors.get("panels_expected", 0),
            "extras": list(spec.get("extras", []))}
    if raster:                                              # R6: passes under the vector drawing (drawkit_raster)
        out.update(raster_passes=raster["passes"], px_per_mm=raster["px_per_mm"], sun=raster["sun"])
    return out


def _check_passes(h):
    """Raster passes must sit on the drawing window: same corners, pixels = window x px_per_mm, a sun for shadow."""
    x0, y0, x1, y1 = h["drawing_bbox_mm"]
    want, bad = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], []
    for p in h.get("raster_passes", []):
        n = p.get("name")
        if p.get("source") != "rhino":
            bad.append(f"pass {n} source must be 'rhino'")
        if any(abs(a - b) > 0.01 for c, d in zip(p.get("corners_mm", []), want) for a, b in zip(c, d)) or len(p.get("corners_mm", [])) != 4:
            bad.append(f"pass {n} does not match the drawing window")
        if any(abs(p["px"][i] - (w1 - w0) * h.get("px_per_mm", 0)) > 1 for i, (w0, w1) in enumerate(((x0, x1), (y0, y1)))):
            bad.append(f"pass {n} pixel size {p['px']} is not the window at {h.get('px_per_mm')} px/mm")
        if not p.get("path") or not Path(p["path"]).exists():
            bad.append(f"pass {n} file not found: {p.get('path')}")
    if any(p.get("name") == "shadow" for p in h.get("raster_passes", [])) and not (h.get("sun") or {}).get("source"):
        bad.append("shadow pass has no sun record (source document or assumed)")
    return bad


def check(h, requested=()):
    """List of faults; empty means Affinity may arrange this sheet."""
    bad = [f"missing key {k}" for k in ("view", "sheet_mm", "pdf", "drawing_bbox_mm", "materials", "assets")
           if k not in h]
    if h.get("view_type") == "perspective":                 # no scale exists: none may be claimed
        bad += ["perspective has no scale: scale must be null"] if h.get("scale") else []
    elif not isinstance(h.get("scale"), (int, float)):
        bad.append("scale is missing; only a perspective may have none")
    if bad:
        return bad
    items = [(n, i, e) for n in ELEMENTS for i, e in enumerate(h.get(n, []))]
    if h.get("ground_line"):
        items.append(("ground_line", 0, h["ground_line"]))
    for name, i, e in items:
        if e.get("source") != "rhino" or not e.get("rhino_id"):
            bad.append(f"{name}[{i}] has no Rhino id (source must be 'rhino')")
        if name in ("zones", "callouts") and e.get("material") not in h["materials"]:
            bad.append(f"{name}[{i}] material {e.get('material')!r} is not a material of the spec")
    if h.get("rhino_hatches") and not h.get("zones"):
        bad.append(f"0 zones but Rhino drew {h['rhino_hatches']} hatches")
    if len(h.get("panels", [])) < h.get("panels_expected", 0):
        bad.append(f"{len(h.get('panels', []))} panels but the drafter spec lists {h['panels_expected']}")
    w, t = h["sheet_mm"]
    if list(h["drawing_bbox_mm"]) == [0, 0, w, t]:
        bad.append("drawing_bbox_mm is the whole sheet, not the main detail viewport")
    for name, _, e in items:
        for x, y in e.get("outline_mm", []) + e.get("points_mm", []):
            if not (0 <= x <= w and 0 <= y <= t):
                bad.append(f"{name}[{e.get('rhino_id')}] has a point off the sheet")
                break
    for e in h.get("callouts", []):
        x, y = e.get("anchor_mm", [None, None])
        if x is None or not (0 <= x <= h["sheet_mm"][0] and 0 <= y <= h["sheet_mm"][1]):
            bad.append(f"callout {e.get('rhino_id')} anchor is off the sheet")
    bad += [f"extra {x!r} was not requested in the spec" for x in h.get("extras", []) if x not in requested]
    bad += _check_passes(h)
    a = h["assets"]
    for label, path in (("pdf", h["pdf"]), ("assets.root", a.get("root")), ("assets.template", a.get("template"))):
        if not path or not Path(path).exists():
            bad.append(f"{label} file not found: {path}")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b, c = sub.add_parser("build"), sub.add_parser("check")
    b.add_argument("anchors"), b.add_argument("--pdf", required=True), b.add_argument("--spec", required=True)
    b.add_argument("-o", "--out")
    c.add_argument("handoff"), c.add_argument("--spec")
    args = ap.parse_args(argv)
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    if args.cmd == "build":
        h = build(load(args.anchors), args.pdf, load(args.spec))
        out = Path(args.out or Path(args.pdf).with_suffix(".handoff.json"))
        out.write_text(json.dumps(h, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({"out": str(out), "panels": len(h["panels"]), "callouts": len(h["callouts"]),
                          "zones": len(h["zones"])}))
        return 0
    faults = check(load(args.handoff), load(args.spec).get("extras", []) if args.spec else ())
    print(json.dumps({"ok": not faults, "faults": faults}, ensure_ascii=False))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
