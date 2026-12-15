"""R6-fix: registration is measured on output pixels. The first R6 test compared project() with itself and passed (0 px)
while the live interior was misregistered: Rhino moved the vector camera when the view switched to perspective."""
import importlib
import math

import pytest

import test_docstd  # noqa: F401  (puts the script folders on sys.path)

WINDOW, PPM = [0, 0, 270, 180], 2
CUT = {"origin": [20, -48, 1], "normal": [1, 0, 0], "size": [27, 18], "depth": 105, "type": "perspective",
       "camera": {"location": [41, -48, 1], "target": [20, -48, 1], "lens_mm": 28}}
BOXES = [(20 + d, -48 + a, 1 + b) for d, a, b in [(0, 0, 0), (-10, 5, 3), (10, -6, -2), (15, 4, 2), (-15, -5, 1)]]
EDGES = [(i, i ^ k) for i in range(8) for k in (1, 2, 4) if i < i ^ k]


def _dr():
    return importlib.import_module("drawkit_raster")


def _corners(p, h=0.6):
    return [(p[0] + (i & 1) * 2 * h - h, p[1] + (i >> 1 & 1) * 2 * h - h, p[2] + (i >> 2 & 1) * 2 * h - h) for i in range(8)]


def _vector(cam_of_vector):
    dr = _dr()
    cam = dr.camera(CUT, 1000.0, WINDOW)
    cam = dict(cam, location=cam_of_vector)
    lines = []
    for p in BOXES:
        c = [dr.project(q, cam, WINDOW) for q in _corners(p)]
        lines += [[c[a], c[b]] for a, b in EDGES]
    return dr.draw_lines(lines, WINDOW, PPM)


def _pass():
    """What the raster shows: Rhino's viewport at the true camera (checked live to equal project()), boxes as silhouettes."""
    from PIL import Image, ImageDraw
    dr = _dr()
    cam = dr.camera(CUT, 1000.0, WINDOW)
    img = Image.new("RGBA", tuple(dr.px_size(WINDOW, PPM)), (0, 0, 0, 0))
    for p in BOXES:
        px = [tuple(dr.to_px(dr.project(q, cam, WINDOW), WINDOW, PPM)) for q in _corners(p)]
        for a, b in EDGES:
            ImageDraw.Draw(img).line([px[a], px[b]], fill=(60, 60, 60, 255), width=2)
    return img


def test_vector_from_the_wrong_eye_is_refused_on_pixels():
    dr = _dr()
    wrong = _vector([66.667, -48, 1])              # the camera Rhino pushed back from 21 m to 46.7 m
    with pytest.raises(ValueError, match="not under the vector"):
        dr.check_registration(wrong, _pass())


def test_vector_from_the_true_eye_registers_within_two_px():
    dr = _dr()
    r = dr.check_registration(_vector([41, -48, 1]), _pass())
    assert abs(r["dx"]) <= 2 and abs(r["dy"]) <= 2 and r["match"] >= 0.25


def test_a_plain_shift_is_measured_in_pixels():
    dr = _dr()
    from PIL import ImageChops
    r = dr.registration_px(_vector([41, -48, 1]), ImageChops.offset(_pass(), 5, -3))
    assert (r["dx"], r["dy"]) in ((-5, 3), (5, -3))


class _V:
    """A ViewportInfo as Rhino behaves: switching a parallel view to perspective moves the camera back along its line."""
    def __init__(self):
        self.parallel, self.loc, self.dir = True, [0.0, 0.0, 0.0], [1.0, 0.0, 0.0]

    def SetCameraLocation(self, p):
        self.loc = list(p)

    def SetCameraDirection(self, v):
        self.dir = list(v)

    def SetCameraUp(self, v):
        pass

    def SetFrustum(self, *a):
        pass

    def ChangeToPerspectiveProjection(self, dist, sym, lens):
        if self.parallel:
            self.loc = [a - b / math.hypot(*self.dir) * 45 for a, b in zip(self.loc, self.dir)]
        self.parallel = False


class _P(tuple):
    def __sub__(self, o):
        return _P(a - b for a, b in zip(self, o))

    def DistanceTo(self, o):
        return math.dist(self, o)


def test_perspective_view_keeps_the_camera_where_the_cut_puts_it():
    from types import SimpleNamespace
    from drawkit_rhino import RhinoDraw
    port = RhinoDraw.__new__(RhinoDraw)
    port.rh = SimpleNamespace(Geometry=SimpleNamespace(Point3d=lambda *a: _P(a), Vector3d=SimpleNamespace(ZAxis=(0, 0, 1))))
    port.unit_mm = lambda: 1000.0
    v = _V()
    port._perspective(v, CUT)
    assert v.loc == [41, -48, 1]
