"""Perspective view type (R5c): camera from spec or a named Rhino view, distance bands, one design alternative per view.
Pure functions: no RhinoCommon. All numbers come from standard.json "perspective" and "alternative_default"."""
import math

SENSOR_MM = (36.0, 24.0)                  # 35 mm frame; the picture window at the target is derived from it


def camera(plane, rules, port):
    """Resolve plane["camera"] ({named_view} or {location, target, lens_mm}) to full 3D points in model units.
    A point with two numbers gets the eye height of standard.json perspective.eye_height_mm."""
    cam = plane.get("camera") or {}
    if "named_view" in cam:
        cam = port.named_view_camera(cam["named_view"])
    eye = rules["eye_height_mm"] / port.unit_mm()
    try:
        loc, tgt = (list(cam[k]) for k in ("location", "target"))
        loc = loc if len(loc) == 3 else [*loc, eye]
        tgt = tgt if len(tgt) == 3 else [*tgt, loc[2]]
        lens = cam.get("lens_mm", rules["lens_mm"])
        if len(loc) != 3 or len(tgt) != 3 or math.dist(loc, tgt) <= 0 or lens <= 0:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("camera needs a named_view, or location and target (x, y[, z]) apart, with lens_mm above 0")
    return {"location": loc, "target": tgt, "lens_mm": lens}


def frame(cam, rules, plane):
    """Cut fields of a perspective: normal (target to viewer), window at the target distance, far clip."""
    dist = math.dist(cam["location"], cam["target"])
    width = dist * SENSOR_MM[0] / cam["lens_mm"]
    return {"camera": cam, "origin": cam["target"], "normal": [a - b for a, b in zip(cam["location"], cam["target"])],
            "size": [width, width * SENSOR_MM[1] / SENSOR_MM[0]], "depth": plane.get("depth") or rules["far_factor"] * dist}


def band(depth, target_distance, rules):
    """near, mid or far by distance from the camera, as a fraction of the camera-to-target distance
    (standard.json perspective.bands_of_target_distance), so one rule serves an interior and a street view."""
    b = rules["bands_of_target_distance"]
    return "near" if depth < b["near"] * target_distance else "mid" if depth < b["mid"] * target_distance else "far"


def check_alternative(spec, cut, layers, default=None):
    """One design alternative per view: refuse layers of any other alternative named in spec["alternatives"]."""
    names = spec.get("alternatives", [])
    chosen = cut.get("alternative", names[0] if names and default is None else default)
    if names and chosen not in names:
        raise ValueError(f"unknown alternative {chosen!r}; known: {', '.join(names)}")
    hit = sorted({n for n in names for path in layers if f"::{n}" in path + "::" or path.endswith(n)})
    if len(hit) > 1:
        raise ValueError("mixed alternatives in one view: " + ", ".join(hit) + "; draw one")
    if hit and hit != [chosen]:
        raise ValueError(f"the view draws alternative {chosen!r} but the layers hold {hit[0]!r}")


def silhouette_types(solid_types, outline_types, persp_view, mesh):
    """Rhino segment types that take the heavy silhouette pen. Mesh edges are all Crease or Boundary, so a mesh gets
    only true outlines (else thin twisted meshes print as black wedges); a perspective view uses outlines for all."""
    return outline_types if persp_view or mesh else solid_types
