"""Client for the 3body Blender bridge. Use it from a shell, a script or the MCP server.

Usage:
    py -3 blender_client.py launch               start the open Blender interface with the bridge
    py -3 blender_client.py run "result = bpy.app.version_string"
    py -3 blender_client.py file script.py       run a file in Blender
    py -3 blender_client.py render spec.json [--timeout s] [--fresh] [--override "reason"]
        render a render_spec and WAIT: one heartbeat line each 20 s on stderr, then one short JSON on stdout
        (ok, png, trace, timed_out). It starts a new Blender when the plugin scripts changed or with --fresh.
        --override renders past output.max_rounds (default 3 preview rounds per view); the trace keeps the reason.
Blender program: env BODY3_BLENDER_EXE, then "blender_exe" in <LOCALAPPDATA>/3body/config.json, then blender on PATH."""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # no cache files in the skill folder
sys.path.insert(0, str(HERE))
from blender_bridge import bridge_file, scripts_hash  # noqa: E402

BEAT_S = 20
WAIT_S = 540  # under the 600 s limit of an agent shell tool


def blender_exe():
    """Path of the Blender program: env BODY3_BLENDER_EXE, the user config, PATH. Raise when none is set."""
    cfg = bridge_file().with_name("config.json")
    exe = (os.environ.get("BODY3_BLENDER_EXE")
           or (json.loads(cfg.read_text(encoding="utf-8")).get("blender_exe") if cfg.is_file() else None)
           or shutil.which("blender"))
    if not exe:
        raise FileNotFoundError(f'Blender not found: set env BODY3_BLENDER_EXE or "blender_exe" in {cfg}')
    return exe


def send(code, timeout=900, info=None):
    """Run code in the open Blender. Return the bridge response dict."""
    info = info or json.loads(bridge_file().read_text(encoding="utf-8"))
    with socket.create_connection((info["host"], info["port"]), timeout=timeout) as s, s.makefile("rwb") as f:
        f.write((json.dumps({"token": info["token"], "code": code}) + "\n").encode())
        f.flush()
        return json.loads(f.readline())


def alive(info=None):
    try:
        return send("result = bpy.app.version_string", timeout=5, info=info).get("ok", False)
    except (OSError, ValueError, KeyError):
        return False


def _info():
    try:
        return json.loads(bridge_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def launch(wait_s=60, fresh=False):
    """Start Blender with its interface and the bridge. Return when the bridge answers. An open Blender is
    kept only when it started with the same plugin scripts and fresh is False. The old one is never closed."""
    old = _info()
    if alive():
        if not fresh and old.get("scripts_hash") == scripts_hash():
            return True
        print(f"new Blender: the open one (pid {old.get('pid', 'unknown')}) stays open; close it if you "
              "launched it", file=sys.stderr)
    exe = blender_exe()
    subprocess.Popen([exe, "--python", str(HERE / "blender_bridge.py")], creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
    end = time.time() + wait_s
    while time.time() < end:
        time.sleep(1)
        if _info().get("token") != old.get("token") and alive():  # the old Blender answers too: wait for the new one
            return True
    return False


def render_code(spec_path):
    return (f"import sys; sys.dont_write_bytecode = True; sys.path.insert(0, {str(HERE)!r})\n"
            "import importlib, render_core, render_spec, project, framing, look, vegetation, asset_library\n"
            "import blender_engine, backend_blender, render_check, planting, scatter, stages, textures, surfaces\n"
            "import light, metrics, polyhaven, grade, gate, plate, people, passes\n"
            "for m in (render_core, render_spec, project, framing, look, vegetation, asset_library, render_check, planting, scatter,\n"
            "          blender_engine, stages, textures, surfaces, light, metrics, polyhaven, grade, gate, plate, people, passes,\n"
            "          backend_blender): importlib.reload(m)\n"
            f"blender_engine.HOLD_EXPOSURE = blender_engine.explicit_exposure({str(spec_path)!r})\n"
            "import os; _fresh = '_3body_rendered' not in globals(); _3body_rendered = True\n"  # the namespace lives as long as Blender
            f"result = backend_blender.run({str(spec_path)!r})\n"
            "result.update(pid=os.getpid(), fresh_process=_fresh)\n")


def render(argv):
    """The one render call: launch, start, wait in the foreground, print the short JSON. Return the exit code."""
    ap = argparse.ArgumentParser(prog="blender_client.py render")
    ap.add_argument("spec")
    ap.add_argument("--timeout", type=float, default=WAIT_S)
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--override")
    a = ap.parse_args(argv)
    import blender_engine as be
    info, box, t0 = {}, {}, time.time()

    def work():
        try:
            if not launch(fresh=a.fresh):
                box["out"] = {"ok": False, "error": "Blender did not start the bridge; see its console"}
                return
            box["out"] = be.render_wait(a.spec, send, render_code(a.spec), timeout_s=a.timeout,
                                        override=a.override, info=info)
        except Exception as e:  # the caller reads JSON, also for a fault
            box["out"] = {"ok": False, "error": f"{type(e).__name__}: {e}"[-600:]}

    th = threading.Thread(target=work, daemon=True)  # the limit holds also when a socket read hangs
    th.start()
    while th.is_alive() and time.time() - t0 < a.timeout:
        th.join(max(0.0, min(BEAT_S, a.timeout - (time.time() - t0))))
        if th.is_alive():
            print(f"rendering {time.time() - t0:.0f} s of {a.timeout:.0f} s", file=sys.stderr, flush=True)
    out = box.get("out") or {"ok": False, "timed_out": True,
                             "error": "time limit; Blender may still render: look for the PNG and trace first"}
    out.setdefault("timed_out", "timed_out" in out.get("warnings", []))
    pngs = info.get("images", [])
    out.update(png=pngs, trace=[str(Path(p).with_suffix(".trace.json")) for p in pngs])
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1


def main(argv=None):
    argv = argv or sys.argv[1:]
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if not argv:
        print(__doc__)
        return 2
    cmd, arg = argv[0], (argv[1] if len(argv) > 1 else "")
    if cmd == "launch":
        ok = launch()
        print("bridge ready" if ok else "bridge did not answer; check the Blender console")
        return 0 if ok else 1
    if cmd == "render":
        return render(argv[1:])
    code = {"run": arg, "file": Path(arg).read_text(encoding="utf-8") if cmd == "file" else ""}.get(cmd)
    if code is None:
        print(f"unknown command {cmd!r}")
        return 2
    r = send(code)
    print(json.dumps(r, indent=1, ensure_ascii=False))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
