"""Client for the 3body Blender bridge. Use it from a shell, a script or the MCP server.

Usage:
    py -3 blender_client.py launch               start the open Blender interface with the bridge
    py -3 blender_client.py run "result = bpy.app.version_string"
    py -3 blender_client.py file script.py       run a file in Blender
    py -3 blender_client.py render spec.json     render a render_spec with backend_blender (Blender shows it)
Blender program: env BODY3_BLENDER_EXE, then "blender_exe" in <LOCALAPPDATA>/3body/config.json, then blender on PATH."""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from blender_bridge import bridge_file  # noqa: E402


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


def launch(wait_s=60):
    """Start Blender with its interface and the bridge. Return when the bridge answers."""
    if alive():
        return True
    exe = blender_exe()
    subprocess.Popen([exe, "--python", str(HERE / "blender_bridge.py")], creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
    end = time.time() + wait_s
    while time.time() < end:
        time.sleep(1)
        if alive():
            return True
    return False


def render_code(spec_path):
    return (f"import sys; sys.dont_write_bytecode = True; sys.path.insert(0, {str(HERE)!r})\n"
            "import importlib, render_core, render_spec, project, framing, look, vegetation, asset_library\n"
            "import blender_engine, backend_blender, render_check, planting, scatter, stages, textures, surfaces\n"
            "import light, metrics, polyhaven, grade, gate, plate\n"
            "for m in (render_core, render_spec, project, framing, look, vegetation, asset_library, render_check, planting, scatter,\n"
            "          blender_engine, stages, textures, surfaces, light, metrics, polyhaven, grade, gate, plate,\n"
            "          backend_blender): importlib.reload(m)\n"
            f"result = backend_blender.run({str(spec_path)!r})\n")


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
    code = {"run": arg, "file": Path(arg).read_text(encoding="utf-8") if cmd == "file" else "",
            "render": render_code(arg) if cmd == "render" else ""}.get(cmd)
    if code is None:
        print(f"unknown command {cmd!r}")
        return 2
    r = send(code)
    print(json.dumps(r, indent=1, ensure_ascii=False))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
