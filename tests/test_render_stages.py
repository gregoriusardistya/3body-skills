"""Time per stage, peak RAM and plant count in the render trace (stages.py, planting laps), without Blender."""
import json
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/3body-render/scripts"))
import blender_engine as be  # noqa: E402
import planting as pl  # noqa: E402
import stages as sg  # noqa: E402


def clock(*times):
    t = iter(times)
    return sg.Stages(now=lambda: next(t))


def test_lap_fills_the_stage_and_its_timing_step():
    s = clock(0, 1, 3, 6, 10, 15)
    for name in ("hash", "import_glb", "reframe_bvh", "planting_instance", "check"):
        s.lap(name)
    assert s.stages == {"hash": 1, "import_glb": 2, "reframe_bvh": 3, "planting_instance": 4, "check": 5}
    assert s.t == {"hash": 1, "import_or_reuse": 2, "bvh": 3, "setup": 4}
    assert set(s.t) <= set(be.TIMING_KEYS)


def test_render_is_split_at_the_first_sample():
    s = clock(0, 100, 130, 134)
    s.render_begin()
    s.on_stats("Scene | Synchronizing object")
    s.on_stats("Scene | Sample 1/64")
    s.on_stats("Scene | Sample 2/64")
    s.render_end()
    assert s.stages == {"cycles_sync": 30, "render_samples": 4}


def test_render_without_sample_stats_is_one_stage():
    s = clock(0, 100, 140)
    s.render_begin()
    s.render_end()
    assert s.stages == {"render": 40}


def test_peak_ram_is_a_positive_number_or_none():
    mb = sg.peak_ram_mb()
    assert mb is None or mb > 1


def test_plant_count_leaves_out_people():
    assert sg.plant_count({"pine": 3, "fern": 2, "man": 4}, people_id="man") == 5


def test_planting_apply_reports_its_three_stages(tmp_path, monkeypatch):
    (tmp_path / "p.json").write_text(json.dumps([]), encoding="utf-8")
    link = types.SimpleNamespace(link=lambda o: None)
    bpy = types.SimpleNamespace(data=types.SimpleNamespace(collections=types.SimpleNamespace(
        new=lambda n: types.SimpleNamespace(objects=link))))
    monkeypatch.setitem(sys.modules, "bpy", bpy)
    import scatter
    for name, fake in (("purge", lambda *a: None), ("release", lambda: None), ("scene_triangles", lambda: ([], [])), ("surface", lambda *a: [])):
        monkeypatch.setattr(scatter, name, fake)
    spec = {"planting": {"placements": str(tmp_path / "p.json"), "layers": {}},
            "views": [{"camera": {"eye": [0, 0, 0], "target": [1, 1, 1]}}]}
    seen = []
    pl.apply(types.SimpleNamespace(collection=types.SimpleNamespace(children=link)), spec, None, None, "x", seen.append)
    assert seen == ["planting_raycast", "planting_plan", "planting_instance"]


def test_each_stage_records_its_ram(monkeypatch):
    ram = iter([(100, 100), (900, 1200), (500, 1200), (700, 1300)])
    monkeypatch.setattr(sg, "ram_mb", lambda: next(ram))
    s = clock(0, 1, 2, 3, 4, 5)
    s.lap("hash")
    s.lap("import_glb")
    s.render_begin()
    s.on_stats("Sample 1/4")
    s.render_end()
    assert s.ram["import_glb"] == {"ram_mb": 900, "peak_mb": 1200}
    assert s.ram["cycles_sync"]["ram_mb"] == 500 and s.ram["render_samples"]["peak_mb"] == 1300
