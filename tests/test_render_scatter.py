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


def test_a_removed_point_does_not_change_the_other_plants():
    """One shared random sequence gave a different front bed after 3 more points (round 10)."""
    tris = np.array(quad(0, 0, 10, 10, 1.0) + quad(0, 0, 5, 10, 1.1), float)
    full = sc.surface(tris[:2], ["Land", "Land"], [RULE], 3, None)
    part = sc.surface(tris, ["Land", "Land", "Road", "Road"], [RULE], 3, None)
    assert 0 < len(part) < len(full) and all(i in full for i in part)
    few = sc.groups(part, {"g": 3, "h": 5}, 7)
    many = sc.groups(full, {"g": 3, "h": 5}, 7)
    assert all(row in many[a] for a, rows in few.items() for row in rows)


def test_groups_put_a_far_instance_on_the_far_variant():
    inst = [{"id": "a", "at": [n, 0, 0], "height": 1.0, "turn": 0.0} for n in range(40)]
    near = [v for _, v in sc.groups(inst, {"a": 3}, 7)["a"]]
    far = [v for _, v in sc.groups([dict(i, far=True) for i in inst], {"a": 3}, 7)["a"]]
    assert set(near) == {0, 1, 2} and far == [v + 3 for v in near]


def test_release_removes_only_the_linked_meshes_that_no_plant_uses(monkeypatch):
    import types

    class ID(types.SimpleNamespace):
        __hash__ = object.__hash__
    used, spare, own = ID(library="L"), ID(library="L"), ID(library=None)

    def obj(data, library=None, instance_collection=None):
        return ID(type="MESH", data=data, library=library, instance_collection=instance_collection)
    linked_used, linked_spare = obj(used, "L"), obj(spare, "L")
    col = ID(library="L", all_objects=[linked_used, linked_spare])
    gone = []
    data = types.SimpleNamespace(objects=[obj(used), obj(own), linked_used, linked_spare], meshes=[used, spare, own],
                                 collections=[col], batch_remove=gone.extend)
    monkeypatch.setitem(sys.modules, "bpy", types.SimpleNamespace(data=data))
    sc.release()
    assert sorted(map(id, gone)) == sorted(map(id, [spare, linked_spare, col]))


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


def test_a_moved_plant_follows_the_ground_and_leaves_the_road_free():
    """The spread moved plants onto the asphalt and kept the height of the proxy."""
    tris = np.array(quad(0, 0, 5, 10, 1.0) + quad(5, 0, 10, 10, 1.2) + quad(0, 8, 5, 10, 6.0), float)
    names = ["Land", "Land", "Road", "Road", "Roof", "Roof"]

    def plant(x, y, moved=True):
        return {"id": "g", "at": [x, y, 0.8], "height": 1.0, "turn": 0.0, "moved": moved}
    inst = [plant(2, 5), plant(7, 5), plant(2, 9), plant(20, 5), plant(7, 6, moved=False)]
    out = sc.ground(inst, tris, names, ["Road*"])
    assert [i["at"] for i in out] == [[2, 5, 1.0], [7, 6, 0.8]]
