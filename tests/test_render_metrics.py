"""3body-render metrics: log_render appends one render event to the shared usage log."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import metrics  # noqa: E402

TRACE = {"spec": {"engine": "rhino", "quality": "preview", "output": {"width": 800, "height": 600}}, "view": "front",
         "model_sha256": "abc", "samples": 64, "vertical_drift_px": 0.2, "scene": {"trees": 3, "cars": [1, 2]}}


def test_event_fields(tmp_path, monkeypatch):
    log = tmp_path / "u.jsonl"
    monkeypatch.setenv("THREEBODY_USAGE_LOG", str(log))
    ev = metrics.log_render(TRACE, 12.3456, {"ok": True, "faults": [], "mean_luminance": 0.4})
    row = json.loads(log.read_text())
    assert row == ev and row["type"] == "render" and row["ts"]
    assert (row["engine"], row["view"], row["seconds"], row["samples"]) == ("rhino", "front", 12.346, 64)
    assert (row["width"], row["height"], row["drift_px"]) == (800, 600, 0.2)
    assert row["check"]["ok"] is True and row["check"]["mean_luminance"] == 0.4
    assert len(row["spec_sha256"]) == 64 and row["model_sha256"] == "abc"
    assert row["scene"] == {"trees": 3, "cars": 2}


def test_check_is_optional_and_log_path_rules(tmp_path, monkeypatch):
    monkeypatch.delenv("THREEBODY_USAGE_LOG", raising=False)
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "peta.json").write_text("{}")
    deep = tmp_path / "a" / "b"
    deep.mkdir(parents=True)
    assert metrics.log_path(start=deep) == tmp_path / "state" / "skill-usage.jsonl"
    ev = metrics.log_render(TRACE, 1, start=deep)
    assert "check" not in ev
    assert len((tmp_path / "state" / "skill-usage.jsonl").read_text().splitlines()) == 1


def test_same_spec_same_hash():
    assert metrics.spec_sha256({"a": 1, "b": 2}) == metrics.spec_sha256({"b": 2, "a": 1})
