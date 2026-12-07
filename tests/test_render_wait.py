"""3body-render: one render call that waits, a fresh Blender on new scripts, a round budget, explicit exposure."""
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import blender_bridge as bb  # noqa: E402
import blender_client as bc  # noqa: E402
import blender_engine as be  # noqa: E402


def make_spec(tmp_path, views=("eye",), **output):
    spec = {"mood": "overcast", "views": [{"name": n} for n in views], "output": {"dir": str(tmp_path), **output}}
    f = tmp_path / "spec.json"
    f.write_text(json.dumps(spec), encoding="utf-8")
    return f


def fake_blender(tmp_path, views=("eye",), fresh=True):
    def send(code, timeout=900, info=None):
        images = [str(tmp_path / f"{v}.png") for v in views]
        for v, p in zip(views, images):
            t = {"view": v, "image": p, "device": "GPU", "check_ok": True, "ram_mb": 12000, "ram_stages": {"a": 1}}
            Path(p).with_suffix(".trace.json").write_text(json.dumps(t), encoding="utf-8")
        return {"ok": True, "result": {"images": images, "pid": 4242, "fresh_process": fresh}}
    return send


@pytest.fixture(autouse=True)
def no_image_reads(monkeypatch):
    monkeypatch.setattr(be, "host_looks", lambda pngs: [None] * len(pngs))
    monkeypatch.setattr(be, "_gate", lambda *a: {"ok": True, "rules": []})


def read_trace(tmp_path, view="eye"):
    return json.loads((tmp_path / f"{view}.trace.json").read_text(encoding="utf-8"))


def run_cli(monkeypatch, capsys, send, *args):
    monkeypatch.setattr(bc, "launch", lambda **kw: True)
    monkeypatch.setattr(bc, "send", send)
    code = bc.main(["render", *map(str, args)])
    out = capsys.readouterr()
    return code, json.loads(out.out), out.err


def test_cli_waits_and_prints_short_json(tmp_path, monkeypatch, capsys):
    code, out, _ = run_cli(monkeypatch, capsys, fake_blender(tmp_path), make_spec(tmp_path))
    assert code == 0 and out["ok"] and out["timed_out"] is False
    assert out["png"] == [str(tmp_path / "eye.png")] and out["trace"] == [str(tmp_path / "eye.trace.json")]


def test_cli_returns_within_the_limit_when_blender_hangs(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bc, "BEAT_S", 0.1)
    t0 = time.time()
    code, out, err = run_cli(monkeypatch, capsys, lambda *a, **k: time.sleep(30), make_spec(tmp_path),
                             "--timeout", "0.5")
    assert code == 1 and out["timed_out"] is True and not out["ok"] and time.time() - t0 < 5
    assert err.count("rendering") >= 2


def test_trace_records_the_process(tmp_path, monkeypatch, capsys):
    run_cli(monkeypatch, capsys, fake_blender(tmp_path), make_spec(tmp_path))
    t = read_trace(tmp_path)
    assert t["pid"] == 4242 and t["fresh_process"] is True and t["scripts_hash"] == bb.scripts_hash()
    assert t["round_index"] == 1 and t["ram_mb"] == 12000


def test_ram_is_dropped_in_a_used_process(tmp_path):
    be.render_wait(make_spec(tmp_path), fake_blender(tmp_path, fresh=False), "code")
    t = read_trace(tmp_path)
    assert t["fresh_process"] is False and "ram_mb" not in t and "ram_stages" not in t


def test_fourth_round_needs_a_recorded_override(tmp_path):
    spec, send = make_spec(tmp_path), fake_blender(tmp_path)
    for _ in range(3):
        assert be.render_wait(spec, send, "code")["ok"]
    refused = be.render_wait(spec, lambda *a, **k: pytest.fail("rendered over budget"), "code")
    assert not refused["ok"] and "--override" in refused["error"]
    assert be.render_wait(spec, send, "code", override="owner wants dusk")["ok"]
    t = read_trace(tmp_path)
    assert t["round_index"] == 4 and t["override"] == "owner wants dusk"


def test_budget_is_per_view_and_finals_are_free(tmp_path):
    be.render_wait(make_spec(tmp_path, max_rounds=1), fake_blender(tmp_path), "code")
    other = make_spec(tmp_path, views=("aerial",), max_rounds=1)
    assert be.render_wait(other, fake_blender(tmp_path, views=("aerial",)), "code")["ok"]
    assert be.round_budget({"quality": "final", "views": [{"name": "eye"}],
                            "output": {"dir": str(tmp_path), "max_rounds": 1}}, None) == {}


def test_a_failed_start_does_not_use_a_round(tmp_path):
    spec = make_spec(tmp_path, max_rounds=1)
    assert not be.render_wait(spec, lambda *a, **k: {"ok": False, "error": "boom"}, "code")["ok"]
    assert be.render_wait(spec, fake_blender(tmp_path), "code")["ok"]


@pytest.mark.parametrize("bridge_hash,fresh,started", [("same", False, 0), ("old", False, 1), (None, False, 1),
                                                       ("same", True, 1)])
def test_launch_starts_a_new_blender_for_new_scripts(tmp_path, monkeypatch, bridge_hash, fresh, started):
    f, popen = tmp_path / "bridge.json", []
    info = {"token": "a", "pid": 1, "scripts_hash": bb.scripts_hash() if bridge_hash == "same" else bridge_hash}
    f.write_text(json.dumps(info))

    def start(*a, **k):
        popen.append(a)
        f.write_text(json.dumps({"token": "b", "pid": 2, "scripts_hash": bb.scripts_hash()}))
    monkeypatch.setattr(bc, "bridge_file", lambda: f)
    monkeypatch.setattr(bc, "alive", lambda info=None: True)
    monkeypatch.setattr(bc, "blender_exe", lambda: "blender")
    monkeypatch.setattr(bc.subprocess, "Popen", start)
    monkeypatch.setattr(bc.time, "sleep", lambda s: None)
    assert bc.launch(fresh=fresh) and len(popen) == started


def test_scripts_hash_follows_the_bytes(tmp_path):
    (tmp_path / "a.py").write_text("1")
    first = bb.scripts_hash(tmp_path)
    (tmp_path / "a.py").write_text("2")
    assert bb.scripts_hash(tmp_path) != first


def test_explicit_exposure_never_renders_twice(tmp_path, monkeypatch):
    spec = {"mood": "overcast", "project": {"data": {"moods": {"overcast": {"exposure_ev": -0.75}}}}}
    f = tmp_path / "s.json"
    f.write_text(json.dumps(spec))
    assert be.explicit_exposure(f) is True
    monkeypatch.setattr(be, "HOLD_EXPOSURE", True)
    monkeypatch.setattr(be, "look_numbers", lambda png: pytest.fail("read the image to trim it"))
    view = {}
    assert be.exposure_trim(None, "x.png", view, {}, [0.3, 0.6]) is False and "exposure_trim" not in view
    f.write_text(json.dumps({"mood": "overcast"}))
    assert be.explicit_exposure(f) is False
    assert "blender_engine.HOLD_EXPOSURE = blender_engine.explicit_exposure(" in bc.render_code(f)
