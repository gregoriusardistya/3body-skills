"""R2b 3body-render: the Blender bridge is local, needs the token, and returns results, stdout and errors."""
import json
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "scripts"))
import blender_bridge as bb  # noqa: E402
import blender_client as bc  # noqa: E402


@pytest.fixture
def bridge(tmp_path):
    b = bb.Bridge({"answer": 42}, port=0, token="t0ken")
    stop = threading.Event()

    def loop():  # stands in for Blender's main-thread timer
        while not stop.is_set():
            b.pump()
            time.sleep(0.01)

    threading.Thread(target=loop, daemon=True).start()
    info = json.loads(b.publish(tmp_path / "bridge.json").read_text())
    yield b, info
    stop.set()
    b.close()


def test_binds_localhost_only(bridge):
    b, info = bridge
    assert info["host"] == "127.0.0.1" and b.sock.getsockname()[0] == "127.0.0.1"


def test_runs_code_with_result_and_stdout(bridge):
    _, info = bridge
    r = bc.send("print('hi'); result = answer + 1", info=info)
    assert r == {"ok": True, "result": 43, "stdout": "hi\n", "error": ""}


def test_wrong_token_is_refused(bridge):
    _, info = bridge
    r = bc.send("result = 1", info={**info, "token": "nope"})
    assert not r["ok"] and "refused" in r["error"]


def test_errors_come_back_as_text(bridge):
    _, info = bridge
    r = bc.send("1/0", info=info)
    assert not r["ok"] and "ZeroDivisionError" in r["error"]


def test_stdout_is_capped_to_the_tail():
    r = bb.execute("print('x' * 9000 + 'END')", {})
    assert len(r["stdout"]) == bb.STDOUT_MAX and r["stdout"].endswith("END\n")


def test_result_must_be_json(bridge):
    _, info = bridge
    assert not bc.send("result = object()", info=info)["ok"]


def test_new_token_each_start():
    a, b = bb.Bridge({}, port=0), bb.Bridge({}, port=0)
    try:
        assert a.token != b.token and len(a.token) == 32
    finally:
        a.close()
        b.close()


def test_render_code_reloads_and_calls_backend(tmp_path):
    code = bc.render_code(tmp_path / "s.json")
    assert "backend_blender.run(" in code and "importlib.reload" in code
    compile(code, "x", "exec")


def test_second_bridge_takes_another_port(bridge):
    b, _ = bridge
    other = bb.Bridge({}, port=b.port)
    try:
        assert other.port != b.port
    finally:
        other.close()
