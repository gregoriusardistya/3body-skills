import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/3body-render/scripts"))
import scatter as sc  # noqa: E402


def quad(x0, y0, x1, y1, z):
    """Two triangles, normal up."""
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return [(a, b, c), (a, c, d)]


def test_top_surface_takes_the_highest_triangle_and_misses_outside():
    tris = np.array(quad(0, 0, 10, 10, 1.0) + quad(0, 0, 4, 10, 3.0), float)
    z, tri = sc.top_surface(tris, np.array([[2.0, 5.0], [8.0, 5.0], [20.0, 5.0]]))
    assert z[:2].tolist() == [3.0, 1.0] and tri[2] == -1
    assert tri[0] in (2, 3) and tri[1] in (0, 1)


def test_top_surface_equals_the_naive_ray():
    rng = np.random.default_rng(1)
    tris = rng.uniform(0, 20, (300, 1, 3)) + rng.uniform(-3, 3, (300, 3, 3))
    pts = rng.uniform(-2, 22, (500, 2))
    z, tri = sc.top_surface(tris, pts, cell=1.5)
    for i, (x, y) in enumerate(pts):
        best = None
        for a, b, c in tris:
            det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / det
            v = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / det
            if u >= 0 and v >= 0 and u + v <= 1:
                h = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])
                best = h if best is None else max(best, h)
        assert (tri[i] == -1) if best is None else abs(z[i] - best) < 1e-6


RULE = {"on": ["Land*"], "ids": ["g", "h"], "per_m2": 4, "height_m": [0.1, 0.3], "area": [0, 0, 10, 10]}


def test_surface_leaves_covered_and_steep_places_free_and_is_seeded():
    tris = np.array(quad(0, 0, 10, 10, 1.0) + quad(0, 0, 5, 10, 1.1), float)
    names = ["Land", "Land", "Road", "Road"]
    a = sc.surface(tris, names, [dict(RULE, sink_m=0.5)], 3, None)
    assert a == sc.surface(tris, names, [dict(RULE, sink_m=0.5)], 3, None)
    assert 150 <= len(a) <= 250 and all(i["at"][0] >= 5 and abs(i["at"][2] - 0.5) < 1e-9 for i in a)
    steep = np.array([((0, 0, 0), (10, 0, 30), (10, 10, 30)), ((0, 0, 0), (10, 10, 30), (0, 10, 0))], float)
    assert sc.surface(steep, ["Land", "Land"], [RULE], 3, None) == []


def test_groups_keep_the_variant_order_of_one_shared_seed():
    inst = [{"id": i, "at": [n, 0, 0], "height": 1.0, "turn": 0.0} for n, i in enumerate("abab")]
    groups = sc.groups(inst, {"a": 3, "b": 5}, seed=7)
    rng = random.Random(7)
    want = [rng.choice(range(3 if i["id"] == "a" else 5)) for i in inst]
    assert [v for _, v in groups["a"]] == want[0::2] and [v for _, v in groups["b"]] == want[1::2]


def test_library_asset_instances_are_not_expanded_to_triangles(monkeypatch):
    """Thousands of instances of a heavy asset gave a MemoryError."""
    import types
    ns = types.SimpleNamespace
    me = ns(as_pointer=lambda: 1, vertices=_Array([0, 0, 0, 1, 0, 0, 0, 1, 0]), loop_triangles=_Array([0, 1, 2]))

    def inst(name, parent=None):
        return ns(object=ns(type="MESH", name=name, data=me), parent=parent and ns(name=parent), matrix_world=np.eye(4))
    deps = ns(object_instances=[inst("Land|1"), inst("3BODY RENDER assets::tree"), inst("leaf", "3BODY RENDER assets::person")])
    monkeypatch.setitem(sys.modules, "bpy", ns(context=ns(evaluated_depsgraph_get=lambda: deps)))
    tris, names = sc.scene_triangles()
    assert names == ["Land"] and tris.shape == (1, 3, 3)


class _Array(list):
    def __len__(self):
        return super().__len__() // 3

    def foreach_get(self, _, out):
        out[:] = list(iter(self))
