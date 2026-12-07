"""Time per stage of one render round, plus peak RAM and plant count for the trace.

Stages.lap(name) adds the time since the last lap to stages[name] and to its step of trace["timing"].
render_begin / on_stats / render_end split a render into the Cycles scene sync and the samples.
on_stats runs on the render thread: it reads the clock only and never touches bpy."""
import ctypes
import sys
import time

import blender_engine as be

STEP = {"hash": "hash", "import_glb": "import_or_reuse", "reframe_bvh": "bvh", "check": None}  # others: "setup"


class Stages(be.Clock):
    def __init__(self, now=time.time):
        super().__init__(now)
        self.stages, self.began, self.sampled = {}, None, None
        self.ram = {}  # stage: {"ram_mb": working set at its end, "peak_mb": process peak until then}

    def _add(self, d, key, seconds):
        d[key] = round(d.get(key, 0.0) + seconds, 2)

    def lap(self, name):
        """name None: start the next lap without a record."""
        n = self.now()
        if name:
            self._mem(name)
            self._add(self.stages, name, n - self.last)
            step = STEP.get(name, "setup")
            if step:
                self._add(self.t, step, n - self.last)
        self.last = n

    def render_begin(self, handlers=None):
        """handlers: bpy.app.handlers.render_stats. Call unwatch with the same list after the render."""
        self.began, self.sampled = self.now(), None
        if handlers is not None:
            handlers.append(self.on_stats)

    def unwatch(self, handlers):
        while self.on_stats in handlers:
            handlers.remove(self.on_stats)

    def on_stats(self, *args):
        if self.sampled is None and any(isinstance(a, str) and "Sample " in a for a in args):
            self.sampled = self.now()
            self._mem("cycles_sync")  # ctypes only: safe on the render thread

    def _mem(self, name):
        now, peak = ram_mb()
        if peak is not None:
            self.ram[name] = {"ram_mb": now, "peak_mb": peak}

    def render_end(self):
        end = self.now()
        self._mem("render" if self.sampled is None else "render_samples")
        if self.sampled is None:
            self._add(self.stages, "render", end - self.began)
        else:
            self._add(self.stages, "cycles_sync", self.sampled - self.began)
            self._add(self.stages, "render_samples", end - self.sampled)


def peak_ram_mb():
    """Peak working set of this process since it started (Windows). None on other systems."""
    return ram_mb()[1]


def ram_mb():
    """(working set, peak working set) of this process in MB; (None, None) on other systems."""
    if sys.platform != "win32":
        return None, None
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("peak_ws", "ws", "peak_paged", "paged", "peak_nonpaged", "nonpaged",
                                           "pagefile", "peak_pagefile")]
    c = Counters(cb=ctypes.sizeof(Counters))
    kernel = ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    ok = kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return (round(c.ws / 1048576), round(c.peak_ws / 1048576)) if ok else (None, None)


def plant_count(asset_instances, people_id=None):
    """Plant objects in the scene: all asset instances without the people."""
    return sum(n for k, n in asset_instances.items() if k != people_id)
