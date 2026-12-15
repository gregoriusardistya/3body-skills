"""Wiring of the surface materials. A fake bpy records the nodes and links, so the test needs no Blender."""
import json
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/3body-render/scripts"))


class Socket:
    def __init__(self, node, name):
        self.node, self.name, self.default_value = node, name, None


class Sockets(dict):
    def __init__(self, node):
        super().__init__()
        self.node = node

    def __missing__(self, k):
        self[k] = Socket(self.node, k)
        return self[k]


class Node:
    def __init__(self, kind):
        self.kind, self.inputs, self.outputs, self.image = kind, Sockets(self), Sockets(self), None


class Nodes(dict):
    def __init__(self):
        super().__init__({n: Node(n) for n in ("Principled BSDF", "Material Output")})
        self.all = list(self.values())

    def new(self, kind):
        self.all.append(Node(kind))
        return self.all[-1]


class Material:
    def __init__(self):
        self.links, self.displacement_method = [], "BUMP"
        self.node_tree = types.SimpleNamespace(nodes=Nodes(), links=types.SimpleNamespace(new=lambda a, b: self.links.append((a, b))))

    def into(self, node, socket):
        """Kinds of all nodes upstream of one input socket."""
        todo, seen = [a.node for a, b in self.links if b.node is node and b.name == socket], []
        while todo:
            x = todo.pop()
            seen.append(x)
            todo += [a.node for a, b in self.links if b.node is x]
        return seen


class Image(dict):
    def __init__(self, name):
        super().__init__()
        self.name, self.colorspace_settings = name, types.SimpleNamespace(name="")


sys.modules.setdefault("bpy", types.SimpleNamespace(types=types.SimpleNamespace(Image=Image)))
import asset_library as al  # noqa: E402
import surfaces as sf  # noqa: E402

PBR = {"base_color": "#808080", "roughness": 0.8, "tile_m": 2.0}


def build(pbr, keys=("diff", "rough", "nor", "disp")):
    m = Material()
    sf.textured(m, {k: Image(k) for k in keys}, {**PBR, **pbr})
    return m


def images(nodes):
    return {x.image.name for x in nodes if x.image is not None}


def out(m):
    return m.node_tree.nodes["Material Output"]


def bsdf(m):
    return m.node_tree.nodes["Principled BSDF"]


def test_height_map_drives_true_displacement():
    m = build({"relief_m": 0.02, "displace": True})
    assert "disp" in images(m.into(out(m), "Displacement")) and m.displacement_method == "BOTH"


def test_height_map_without_displace_is_a_bump_over_the_normal_map():
    m = build({"relief_m": 0.01})
    up = m.into(bsdf(m), "Normal")
    assert {"disp", "nor"} <= images(up) and any(x.kind == "ShaderNodeBump" for x in up)
    assert not m.into(out(m), "Displacement")


@pytest.mark.parametrize("pbr,keys", [({"relief_m": 0.02, "displace": True}, ("diff", "nor")), ({}, ("diff", "nor", "disp"))])
def test_no_height_map_or_no_relief_keeps_the_normal_map_only(pbr, keys):
    m = build(pbr, keys)
    assert images(m.into(bsdf(m), "Normal")) == {"nor"} and not m.into(out(m), "Displacement")


def test_macro_variation_reaches_colour_and_roughness_and_samples_the_photo_twice():
    m = build({"macro": {"scale_m": 8, "value": 0.2, "rough": 0.1, "mix": 0.5}})
    colour, rough = m.into(bsdf(m), "Base Color"), m.into(bsdf(m), "Roughness")
    assert any(x.kind == "ShaderNodeTexNoise" for x in colour) and any(x.kind == "ShaderNodeTexNoise" for x in rough)
    assert sum(1 for x in colour if x.image is not None and x.image.name == "diff") == 2


def test_wear_uses_ambient_occlusion():
    m = build({"wear": {"strength": 0.5, "distance_m": 0.4, "color": "#403830"}})
    assert any(x.kind == "ShaderNodeAmbientOcclusion" for x in m.into(bsdf(m), "Base Color"))


def test_library_and_poly_haven_names_give_the_height_role():
    assert al.image_roles(["A_2K-JPG_Displacement.jpg"]) == {"disp": "A_2K-JPG_Displacement.jpg"}
    assert al.image_roles(["g_disp_4k.png", "g_nor_4k.png"]) == {"disp": "g_disp_4k.png", "nor": "g_nor_4k.png"}


def test_ground_presets_declare_relief_as_data():
    import render_spec as rs
    mats = rs.load_data()["materials"]
    for purpose in rs.load_data()["framing"].values():
        assert purpose["dicing"]["near_m"] > 0 and purpose["dicing"]["pixel_px"] >= 1
    for name in ("asphalt", "stone-paving", "grass", "path-soil", "forest-floor"):
        assert mats[name]["displace"] and 0 < mats[name]["relief_m"] <= 0.1, name


class Mods(list):
    def new(self, name, kind):
        self.append(types.SimpleNamespace(name=name, type=kind))
        return self[-1]

    def get(self, name):
        return next((x for x in self if x.name == name), None)


def thing(x, pbr, area=10.0):
    mat = {"displace_m": pbr} if pbr else {}
    return types.SimpleNamespace(bound_box=[(x, 0, 0), (x + 1, 1, 0)], modifiers=Mods(), data=types.SimpleNamespace(materials=[mat], polygons=[types.SimpleNamespace(area=area)]),
                                 matrix_world=1)


def test_only_displaced_meshes_near_the_camera_are_diced():
    near, far, plain = thing(5, 0.02), thing(500, 0.02), thing(5, 0)
    huge = thing(5, 0.02, area=9000.0)
    far.modifiers.new(sf.DICE, "SUBSURF")  # left over from an earlier round
    n = sf.dice([near, far, plain, huge], (0, 0, 2), {"near_m": 40.0, "pixel_px": 2.0, "max_area_m2": 2500}, world=lambda o, p: p)
    assert n == 1 and not far.modifiers and not plain.modifiers and not huge.modifiers
    mod = near.modifiers[0]
    assert mod.use_adaptive_subdivision and mod.subdivision_type == "SIMPLE" and mod.adaptive_pixel_size == 2.0


def test_paved_ground_relief_has_real_depth():
    """A deep height map reads as waves in low sun: asphalt is 2-4 mm, laid stone under 10 mm."""
    mats = json.loads((Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "data" / "materials.json")
                      .read_text(encoding="utf-8"))
    assert 0.002 <= mats["asphalt"]["relief_m"] <= 0.004 and mats["asphalt"]["grain"]["height_m"] <= 0.003
    assert mats["stone-paving"]["relief_m"] <= 0.01


class DictMaterial(dict, Material):
    def __init__(self, name):
        dict.__init__(self)
        Material.__init__(self)
        self.name = name


def test_material_tags_preset_and_applies_specular(monkeypatch):
    def new_mat(n):
        mat = DictMaterial(n)
        _ = mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"]
        return mat

    fake_bpy = types.SimpleNamespace(
        types=types.SimpleNamespace(Image=Image),
        data=types.SimpleNamespace(materials=types.SimpleNamespace(new=new_mat)),
    )
    monkeypatch.setattr(sf, "bpy", fake_bpy)
    pbr = {"base_color": "#9a9893", "roughness": 0.85, "metallic": 0.0, "specular": 0.18}
    m = sf.material("Site::Wall", pbr, {}, {}, preset="concrete-exposed")
    assert m["3body_preset"] == "concrete-exposed"
    assert m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value == 0.18
    mats = json.loads((Path(__file__).resolve().parents[1] / "skills" / "3body-render" / "data" / "materials.json")
                      .read_text(encoding="utf-8"))
    assert mats["concrete-exposed"]["roughness"] >= 0.80 and mats["concrete-exposed"]["specular"] <= 0.20
    assert mats["grass"]["specular"] <= 0.10
