"""Local bridge that lets the client and the MCP server run Python in the OPEN Blender interface (R2b).

Start Blender with its interface (do not use -b):
    blender.exe --python blender_bridge.py
The bridge listens on 127.0.0.1 only. It writes a new random token to bridge_file() at each start; a request
without that token is refused. Code runs on Blender's main thread through bpy.app.timers, so the user sees
every change. Pattern after ahujasid/blender-mcp (MIT): socket thread + timer queue. No telemetry, no downloads.

Request:  one JSON line {"token": str, "code": str}. The code may set `result` (JSON-serialisable).
Response: one JSON line {"ok": bool, "result": any, "stdout": str, "error": str}."""
import contextlib
import hashlib
import io
import json
import os
import queue
import secrets
import socket
import threading
import traceback
from pathlib import Path

HOST = "127.0.0.1"
PORT = int(os.environ.get("BODY3_BLENDER_PORT", "9877"))
TIMEOUT_S = 900
STDOUT_MAX = 4000  # importers print 100+ KB of log; keep only the tail


def bridge_file():
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "3body" / "blender-bridge.json"


def scripts_hash(root=None):
    """Short hash of the plugin scripts. A Blender that started with another hash can hold old modules."""
    h = hashlib.sha256()
    for p in sorted(Path(root or Path(__file__).resolve().parent).glob("*.py")):
        h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()[:16]


def execute(code, namespace):
    """Run code in namespace; return the response dict. Pure: no Blender import, so tests can call it."""
    out = io.StringIO()
    namespace["result"] = None
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(code, "<3body-bridge>", "exec"), namespace)
        json.dumps(namespace["result"])
        return {"ok": True, "result": namespace["result"], "stdout": out.getvalue()[-STDOUT_MAX:], "error": ""}
    except Exception:
        return {"ok": False, "result": None, "stdout": out.getvalue()[-STDOUT_MAX:],
                "error": traceback.format_exc(limit=6)}


class Bridge:
    """Socket thread puts jobs on a queue; pump() runs them on the caller's (main) thread."""

    def __init__(self, namespace, port=PORT, token=None):
        self.namespace, self.port = namespace, port
        self.token = token or secrets.token_hex(16)
        self.jobs = queue.Queue()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # SO_REUSEADDR on Windows lets a second Blender share the port; its token then fails at random
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.bind((HOST, port))
        except OSError:  # another Blender has the port: take a free one, the bridge file names it
            self.sock.bind((HOST, 0))
        self.sock.listen(4)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def publish(self, path=None):
        path = path or bridge_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"host": HOST, "port": self.port, "token": self.token, "pid": os.getpid(),
                                    "scripts_hash": scripts_hash()}), encoding="utf-8")
        return path

    def _serve(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn):
        with conn, conn.makefile("rwb") as f:
            try:
                req = json.loads(f.readline() or b"{}")
            except ValueError:
                req = {}
            if not secrets.compare_digest(str(req.get("token", "")), self.token):
                resp = {"ok": False, "result": None, "stdout": "", "error": "refused: bad or missing token"}
            else:
                done, box = threading.Event(), {}
                self.jobs.put((req.get("code", ""), box, done))
                resp = box["r"] if done.wait(TIMEOUT_S) else {"ok": False, "result": None, "stdout": "",
                                                              "error": "timeout on Blender main thread"}
            f.write((json.dumps(resp) + "\n").encode())

    def pump(self):
        """Run all queued jobs. Blender calls this from a timer; returns the next interval in seconds."""
        while not self.jobs.empty():
            code, box, done = self.jobs.get()
            box["r"] = execute(code, self.namespace)
            done.set()
        return 0.05

    def close(self):
        self.sock.close()


def start_in_blender():
    import bpy
    bridge = Bridge({"bpy": bpy, "__name__": "__3body__"})
    path = bridge.publish()
    bpy.app.timers.register(bridge.pump, persistent=True)
    print(f"3body bridge: listening on {HOST}:{bridge.port}; token in {path}")
    return bridge


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        _BRIDGE = start_in_blender()
    except ImportError:
        raise SystemExit("Run this inside Blender: blender.exe --python blender_bridge.py")
