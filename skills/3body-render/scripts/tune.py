"""Prompt tuner (S1b, blueprint section 11): a short request -> a full card and a render_spec draft.

    tune(intent_text, model_path=None, reference=None, values=None) -> card
    py -3 tune.py "senja, eye level, warm" --model site.glb --ref ref.jpg [--set mood=overcast] [-o spec.json]

Merge order, later wins: default (purpose preset in framing.json) -> project (project.resolve) -> reference
(look.analyze + look.suggest) -> words of the request (data/lexicon.json) -> explicit values. Every field
carries its source: default | project | reference | user. Card: {fields {name: {value, source}}, questions
(at most 3, only for facts that block a correct render), notes, summary, spec (None while a question blocks)}.
No language parsing beyond lexicon word lookup; no network."""
import argparse
import json
import math
import re
import sys
from pathlib import Path

import look
import project as pj
import render_spec as rs

SOURCES = ("default", "project", "reference", "user")
VIEWS = ("eye", "aerial")
FIELDS = {  # field: rule; look.* fields set the chosen mood preset (spec project.data.moods.<mood>)
    "mood": "a name in moods.json", "purpose": "a name in framing.json", "quality": "preview or final",
    "view": "eye or aerial", "lens": "a name in lenses.json", "look.exposure_ev": "-3..3",
    "look.kelvin": "1500..15000", "look.sun_elevation_deg": "-10..90", "look.haze": "0..1"}
RANGES = {"look.exposure_ev": (-3, 3), "look.kelvin": (1500, 15000), "look.sun_elevation_deg": (-10, 90), "look.haze": (0, 1)}
MAX_QUESTIONS = 3
ASPECT = 1.5  # width / height of the frame
FINAL_SCALE = 4  # final width = preview width x this


def check_value(field, value, data):
    """None when value is good for field, else the fault."""
    if field not in FIELDS:
        return f"{field} is not a tuner field ({', '.join(FIELDS)})"
    names = {"mood": data["moods"], "purpose": data["framing"], "lens": data["lenses"], "quality": rs.QUALITIES, "view": VIEWS}
    if field in names:
        return None if value in names[field] else f"{field} {value!r} must be {FIELDS[field]}"
    lo, hi = RANGES[field]
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and lo <= value <= hi
    return None if ok else f"{field} {value!r} must be a number {lo}..{hi}"


def _lexicon():
    lex = rs._merge(rs._read(rs.DATA / "lexicon.json"), rs._read(rs.al.config_dir() / "lexicon.json"))
    return lex.get("words", {}), lex.get("mood_rank", [])


def _words(text, words, rank):
    """Lexicon hits in text order. Later words win; mood: the highest in rank wins."""
    low, hits = (text or "").lower(), []
    for w in words:
        hits += [(m.start(), w) for m in re.finditer(r"(?<!\w)" + re.escape(w) + r"(?!\w)", low)]
    out, mood = {}, None
    for _, w in sorted(hits):
        for f, v in words[w].items():
            if f == "mood":
                if mood is None or (v in rank and (mood not in rank or rank.index(v) < rank.index(mood))):
                    mood = v
            else:
                out[f] = v
    if mood:
        out["mood"] = mood
    return out


def _defaults(purpose, data):
    fr = data["framing"][purpose]
    out = {"purpose": purpose, "quality": "preview", "view": "eye",
           "lens": next((n for n, l in data["lenses"].items() if l["mm"] == fr["lens_mm"]), "natural-35")}
    if fr.get("sun_elev_deg"):
        out["mood"], out["look.sun_elevation_deg"] = "clear-noon", sum(fr["sun_elev_deg"]) / 2
    else:
        out["mood"] = "overcast"
    return out


def _camera(box, view, lens_mm, fr, north_deg):
    """A first camera on the subject box: from the south-west, the box at about 60% of the frame width."""
    x0, y0, z0, x1, y1, z1 = box
    cx, cy, ht = (x0 + x1) / 2, (y0 + y1) / 2, z1 - z0
    m = sum(fr["margin"]) / 2
    dist = math.hypot(x1 - x0, y1 - y0) / (2 * math.tan(math.atan(18 / lens_mm)) * (1 - 2 * m))
    a = math.radians(225 + (north_deg or 0))
    dx, dy = math.sin(a), math.cos(a)
    if view == "aerial":
        p = math.radians(fr["aerial_deg"])
        eye = [cx + dx * dist * math.cos(p), cy + dy * dist * math.cos(p), z0 + ht / 2 + dist * math.sin(p)]
        target = [cx, cy, z0 + ht / 2]
    else:
        eye, target = [cx + dx * dist, cy + dy * dist, z0 + fr["eye_height_m"]], [cx, cy, z0 + ht * 0.35]
    return [round(v, 3) for v in eye], [round(v, 3) for v in target]


def _mood_over(fields, mood, data, notes):
    sun, over = data["moods"][mood].get("sun"), {}
    for f, key in (("look.exposure_ev", "exposure_ev"), ("look.haze", "haze")):
        if f in fields:
            over[key] = fields[f]["value"]
    if "look.kelvin" in fields:
        k = fields["look.kelvin"]["value"]
        over.update({"sun": {"kelvin": k}} if sun else {"kelvin": k})
    if "look.sun_elevation_deg" in fields:
        if sun:
            over.setdefault("sun", {})["elevation_deg"] = fields["look.sun_elevation_deg"]["value"]
        else:
            notes.append(f"mood {mood} has no sun: look.sun_elevation_deg is not used")
            del fields["look.sun_elevation_deg"]
    return over


def _spec(fields, model, ctx, data, notes):
    v = {k: f["value"] for k, f in fields.items()}
    fr, mood = data["framing"][v["purpose"]], v["mood"]
    lens_mm = data["lenses"][v["lens"]]["mm"]
    eye, target = _camera(ctx["subject_box"], v["view"], lens_mm, fr, ctx.get("north_deg"))
    width = fr["preview"]["width"] * (FINAL_SCALE if v["quality"] == "final" else 1)
    out = {"dir": str(model.parent / ("blender" if v["quality"] == "final" else "blender-preview")),
           "width": width, "height": int(round(width / ASPECT))}
    out.update({"tag": f"{v['view']}-{mood}"} if v["quality"] == "final" else {"round": 1, "samples": fr["preview"]["samples"]})
    over = _mood_over(fields, mood, data, notes)
    return {"version": 1, "engine": "blender", "model": str(model), "output": out,
            "views": [{"name": v["view"], "camera": {"source": "explicit", "eye": eye, "target": target,
                                                     "lens": v["lens"], "lens_mm": lens_mm}}],
            "mood": mood, "purpose": v["purpose"], "quality": v["quality"],
            "project": {"data": rs._merge(ctx.get("data") or {}, {"moods": {mood: over}} if over else {})}}


def tune(intent_text, model_path=None, reference=None, values=None):
    data = rs.load_data()
    for f, val in (values or {}).items():
        bad = check_value(f, val, data)
        if bad:
            raise ValueError(bad)
    words, rank = _lexicon()
    said = _words(intent_text, words, rank)
    model = Path(model_path) if model_path else None
    ctx = pj.resolve(model, {}) if model and model.is_file() else None
    ref = look.suggest(look.analyze(reference)) if reference else {}
    purpose = (values or {}).get("purpose") or said.get("purpose") or (ctx or {}).get("purpose") or "presentation"
    fields = {k: {"value": v, "source": "default"} for k, v in _defaults(purpose, data).items()}
    if ctx:
        if ctx.get("profile") and ctx["purpose"] == purpose:
            fields["purpose"]["source"] = "project"
        for k in ("location", "north_deg"):
            if ctx.get(k) is not None:
                fields[k] = {"value": ctx[k], "source": "project"}
    for src, layer in (("reference", ref), ("user", said), ("user", values or {})):
        fields.update({k: {"value": v, "source": src} for k, v in layer.items()})
    if fields["mood"]["source"] != "default" and fields.get("look.sun_elevation_deg", {}).get("source") == "default":
        del fields["look.sun_elevation_deg"]  # the purpose sun height only goes with the purpose mood
    questions, notes = [], []
    if not model or not model.is_file():
        questions.append("Which model? Give the .glb from rhino_export.py (or a .3dm) with --model.")
    elif not ctx["subject_box"]:
        questions.append("The model has no probe (<model>.probe.json): run rhino_export.py or one Blender render "
                         "so the camera can frame the subject.")
    if ctx and ctx.get("suggestion"):
        questions.append(f"Is layer {ctx['suggestion']['context'][0]} context (out of the framing)? "
                         f"{ctx['suggestion']['reason']}")
    spec = _spec(fields, model, ctx, data, notes) if not questions else None
    summary = " | ".join(f"{k} {f['value']} [{f['source']}]" for k, f in fields.items())
    return {"fields": fields, "questions": questions[:MAX_QUESTIONS], "notes": notes, "summary": summary, "spec": spec}


def _value(text):
    try:
        return json.loads(text)
    except ValueError:
        return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("intent")
    ap.add_argument("--model")
    ap.add_argument("--ref")
    ap.add_argument("--set", action="append", default=[], metavar="FIELD=VALUE")
    ap.add_argument("-o", "--out", help="write the spec here when no question blocks")
    a = ap.parse_args(argv)
    values = {k: _value(v) for k, v in (s.split("=", 1) for s in a.set)}
    card = tune(a.intent, a.model, a.ref, values)
    if a.out and card["spec"]:
        Path(a.out).write_text(json.dumps(card["spec"], indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(card, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
