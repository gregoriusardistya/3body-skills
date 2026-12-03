"""Render metrics (pure Python, no Rhino or Blender import): one `render` event per image in the usage log.
The log path follows scripts/usage.mjs logPath: $THREEBODY_USAGE_LOG, else <3BODY root>/state/skill-usage.jsonl
(root = first parent with state/peta.json), else ~/.3body/skill-usage.jsonl.
Read the data with: node scripts/usage.mjs report --since 7 --skill 3body-render"""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path


def log_path(start=None):
    if os.environ.get("THREEBODY_USAGE_LOG"):
        return Path(os.environ["THREEBODY_USAGE_LOG"])
    d = Path(start or __file__).resolve()
    for p in [d, *d.parents]:
        if (p / "state" / "peta.json").is_file():
            return p / "state" / "skill-usage.jsonl"
    return Path.home() / ".3body" / "skill-usage.jsonl"


def spec_sha256(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def log_render(trace, seconds, check=None, start=None):
    """Append one render event and return it. `trace` is render_core.trace output, `check` is render_check.check output."""
    spec, out = trace["spec"], trace["spec"]["output"]
    ev = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "type": "render",
          "engine": spec.get("engine"), "view": trace.get("view"), "seconds": round(seconds, 3),
          "samples": trace.get("samples"), "width": out.get("width"), "height": out.get("height"),
          "drift_px": trace.get("vertical_drift_px"), "spec_sha256": spec_sha256(spec),
          "model_sha256": trace.get("model_sha256"),
          "scene": {k: v if isinstance(v, (int, float)) else len(v) if hasattr(v, "__len__") else None for k, v in (trace.get("scene") or {}).items()}}
    if check is not None:
        ev["check"] = check
    f = log_path(start)
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
    return ev
