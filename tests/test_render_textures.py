"""RAM: which texture maps go to 8 bits (textures.py), without Blender."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/3body-render/scripts"))
import textures as tx  # noqa: E402


def test_colour_normal_and_data_maps_go_to_8_bits():
    assert tx.candidate("a/leaf_diff.png", "sRGB")
    assert tx.candidate("a/leaf_nor_gl.exr", "Non-Color")


def test_height_maps_sky_and_linear_colour_keep_their_depth():
    assert not tx.candidate("a/bark_disp.png", "Non-Color")
    assert not tx.candidate("a/sky.hdr", "Linear Rec.709")
    assert not tx.candidate("a/leaf_diff.exr", "Linear Rec.709")


def test_cache_name_changes_with_the_file(tmp_path):
    f = tmp_path / "a.png"
    f.write_bytes(b"1")
    first = tx.cache_name(f, f.stat())
    f.write_bytes(b"22")
    assert tx.cache_name(f, f.stat()) != first


def test_plant_maps_are_limited_and_keep_their_shape():
    assert tx.target_size(4096, 2048, tx.PLANT_PX) == (2048, 1024)
    assert tx.target_size(1024, 1024, tx.PLANT_PX) == (1024, 1024)
    assert tx.target_size(4096, 4096, 0) == (4096, 4096)


def test_swap_changes_the_image_nodes_and_no_other_node():
    from types import SimpleNamespace as NS
    tree = NS(nodes=[NS(image="big"), NS(image="other"), NS()])
    assert tx.swap([tree], {"big": "small"}) == {"big"}
    assert [getattr(n, "image", None) for n in tree.nodes] == ["small", "other", None]


def test_a_magenta_picture_is_a_fault():
    import numpy as np
    import render_check as rc
    px = np.full((1000, 3), 0.4)
    assert rc.magenta(px) == []
    px[:20] = (0.9, 0.4, 0.9)
    assert "magenta" in rc.magenta(px)[0]
