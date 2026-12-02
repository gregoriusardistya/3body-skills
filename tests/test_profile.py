"""profile.py: one profile file outside the plugin; a missing key exits 2 with a JSON question."""
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "profile.py"


def run(profile, *keys):
    env = dict(os.environ, THREEBODY_PROFILE=str(profile))
    return subprocess.run([sys.executable, str(SCRIPT), *keys], capture_output=True, text=True, env=env)


def test_known_keys_come_back_as_json(tmp_path):
    p = tmp_path / "p.json"
    p.write_text(json.dumps({"assets_root": "/a", "output_root": "/o"}), encoding="utf-8")
    r = run(p, "assets_root", "output_root")
    assert r.returncode == 0 and json.loads(r.stdout) == {"assets_root": "/a", "output_root": "/o"}


def test_missing_key_exits_2_with_question(tmp_path):
    p = tmp_path / "p.json"
    p.write_text("{}", encoding="utf-8")
    r = run(p, "kop")
    out = json.loads(r.stdout)
    assert r.returncode == 2 and out["ok"] is False and out["missing"] == ["kop"] and "?" in out["question"]


def test_missing_file_is_also_a_question(tmp_path):
    r = run(tmp_path / "none.json", "template")
    assert r.returncode == 2 and json.loads(r.stdout)["missing"] == ["template"]


def test_unknown_key_is_refused(tmp_path):
    assert run(tmp_path / "x.json", "colour").returncode == 2
