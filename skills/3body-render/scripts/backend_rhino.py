"""Rhino 8 Cycles backend (R2): render every view of a render_spec.json inside Rhino, no LLM needed.

Inside Rhino (Script Editor, RunPythonScript, rhinocode, or the Rhino MCP run_python):
    import backend_rhino; backend_rhino.run(r"<project>/spec.json", doc)          # doc = __rhino_doc__ or sc.doc
Command line: set RENDER_SPEC=<project>/spec.json, then Rhino.exe /nosplash /runscript="_-RunPythonScript backend_rhino.py"
The model is imported into the document in metres (no unit scaling) unless the document already holds it
(import_model=False). Clipping planes are hidden for the render; nothing is saved over the source file.
Writes <output.dir>/<view>.png and <view>.trace.json (spec, model hash, Rhino version, vertical drift in px)."""
import json
import os
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import metrics  # noqa: E402
import render_core as rc  # noqa: E402
import render_spec as rs  # noqa: E402
import vegetation as vg  # noqa: E402

import Rhino  # noqa: E402
import System  # noqa: E402

RG = Rhino.Geometry
SAMPLES = {"preview": 64, "final": 600}


def _live_objects(doc):
    return len(list(doc.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings())))


def _import(doc, model):
    """Import with the model's own units. Rhino scales an import into other units, so the camera would miss."""
    if _live_objects(doc):
        raise RuntimeError("import_model needs an empty document; use import_model=False if it holds the model")
    doc.AdjustModelUnitSystem(Rhino.FileIO.File3dm.Read(model).Settings.ModelUnitSystem, False)
    if not doc.Import(model):
        raise RuntimeError(f"Rhino could not import {model}")


def _named_views(model):
    f = Rhino.FileIO.File3dm.Read(model)
    return {v.Name: v.Viewport for v in f.NamedViews}


def _camera(view, named, aspect, ground=None):
    cam = dict(view["camera"])
    if cam.get("eye_height_m") is not None and ground is not None:
        z = _z(ground, cam["eye"][0], cam["eye"][1])
        if z is None:
            raise ValueError(f"view {view['name']!r}: no ground under the eye for eye_height_m")
        cam["eye"] = [cam["eye"][0], cam["eye"][1], z + cam["eye_height_m"]]
    if cam["source"] == "named_view":
        vp = named.get(cam["name"])
        if vp is None:
            raise ValueError(f"named view {cam['name']!r} is not in the model ({', '.join(named)})")
        if not vp.IsPerspectiveProjection:
            raise ValueError(f"named view {cam['name']!r} is parallel; give an explicit perspective camera")
        cam = {"eye": list(vp.CameraLocation), "target": list(vp.TargetPoint), "lens_mm": vp.Camera35mmLensLength}
    return rc.camera_frame(cam, aspect, view.get("vertical_correction", True))


def _apply_camera(view, frame):
    vp = view.ActiveViewport
    vp.ChangeToPerspectiveProjection(True, frame["lens_mm"])
    vp.SetCameraLocations(RG.Point3d(*frame["target"]), RG.Point3d(*frame["eye"]))
    vp.CameraUp = RG.Vector3d.ZAxis
    vp.Camera35mmLensLength = frame["lens_mm"]
    if frame["shift_y"]:
        vi = Rhino.DocObjects.ViewportInfo(vp)
        ok, l, r, b, t, n, f = vi.GetFrustum()
        s = frame["shift_y"] * t
        vi.SetFrustum(l, r, b + s, t + s, n, f)
        vp.SetViewProjection(vi, False)


def _vertical_drift(view, frame, size):
    """Project a 10 m vertical at the aim point to the render's pixel grid; 0 px = verticals are vertical."""
    vp = view.ActiveViewport
    xf = vp.GetTransform(Rhino.DocObjects.CoordinateSystem.World, Rhino.DocObjects.CoordinateSystem.Screen)
    w, _ = vp.Size.Width, vp.Size.Height
    x, y, z = frame["target"]
    pts = []
    for dz in (0, 10):
        p = RG.Point3d(x, y, z + dz)
        p.Transform(xf)
        pts.append((p.X * size[0] / w, p.Y))
    return round(rc.vertical_error_px(pts), 3)


def _lights(doc, mood):
    sun = doc.Lights.Sun
    sun.Enabled = mood["sun"] is not None and mood["sun"]["elevation_deg"] > 0
    sun.SkylightOn = True
    if mood["sun"]:
        sun.ManualControlOn = True
        sun.Altitude, sun.Azimuth = mood["sun"]["elevation_deg"], mood["sun"]["azimuth_deg"]
        sun.Intensity = mood["sun"]["strength"]


def _parts(doc, o, xf=None):
    """(layer path, geometry) for an object; block instances are opened down to their leaf objects."""
    xf = xf or RG.Transform.Identity
    if isinstance(o, Rhino.DocObjects.InstanceObject):
        for sub in o.InstanceDefinition.GetObjects():
            yield from _parts(doc, sub, xf * o.InstanceXform)
        return
    g = o.Geometry.Duplicate()
    g.Transform(xf)
    yield doc.Layers[o.Attributes.LayerIndex].FullPath, g


def _on(path, layers):
    return any(path == k or path.startswith(k + "::") for k in layers)


def _ground(doc, layers):
    """One mesh of every object on the ground layers, for dropping scene points onto the terrain."""
    mesh = RG.Mesh()
    for o in doc.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings()):
        for path, g in _parts(doc, o):
            if not _on(path, layers):
                continue
            if isinstance(g, RG.Extrusion):
                g = g.ToBrep()
            if isinstance(g, RG.Brep):
                for m in RG.Mesh.CreateFromBrep(g, RG.MeshingParameters.FastRenderMesh) or []:
                    mesh.Append(m)
            elif isinstance(g, RG.Mesh):
                mesh.Append(g)
    return mesh


def _z(mesh, x, y):
    t = RG.Intersect.Intersection.MeshRay(mesh, RG.Ray3d(RG.Point3d(x, y, 10000), -RG.Vector3d.ZAxis))
    return None if t < 0 else 10000 - t


def _keep_out(doc, layers, margin=2.0):
    boxes = []
    for o in doc.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings()):
        for path, g in _parts(doc, o):
            if _on(path, layers):
                b = g.GetBoundingBox(True)
                boxes.append([b.Min.X - margin, b.Min.Y - margin, b.Max.X + margin, b.Max.Y + margin])
    return boxes


def _add_mesh(doc, layer, verts, faces):
    m = RG.Mesh()
    for v in verts:
        m.Vertices.Add(*v)
    for f in faces:
        m.Faces.AddFace(*f)
    m.Normals.ComputeNormals()
    a = Rhino.DocObjects.ObjectAttributes()
    a.LayerIndex = _layer(doc, layer)
    return doc.Objects.AddMesh(m, a)


def _layer(doc, path):
    i = doc.Layers.FindByFullPath(path, -1)
    if i >= 0:
        return i
    parent, _, name = path.rpartition("::")
    lay = Rhino.DocObjects.Layer()
    lay.Name = name
    if parent:
        lay.ParentLayerId = doc.Layers[_layer(doc, parent)].Id
    return doc.Layers.Add(lay)


def _scene(doc, spec, data):
    """Add the extras the spec asks for (meshes from vegetation.build), standing on scene.ground_layers."""
    scene = spec.get("scene") or {}
    if not scene:
        return {}
    ground = _ground(doc, scene.get("ground_layers", []))
    keep = _keep_out(doc, (scene.get("trees") or {}).get("keep_clear", []))
    meshes, made = vg.build(scene, data, keep, lambda x, y: _z(ground, x, y), rc.GENERATED)
    for layer, vs, fs in meshes:
        _add_mesh(doc, layer, vs, fs)
    return made


def _atmosphere(doc, mood):
    """Sky gradient, mist, depth of field and filmic tone from the mood preset (Rhino post effects)."""
    rset = doc.RenderSettings
    if mood.get("background"):
        top, bottom = (System.Drawing.Color.FromArgb(*[int(c * 255) for c in rc.hex_rgb(h)]) for h in mood["background"])
        rset.BackgroundStyle = Rhino.Display.BackgroundStyle.Gradient
        rset.BackgroundColorTop, rset.BackgroundColorBottom = top, bottom
    doc.RenderSettings = rset
    pes = doc.RenderSettings.PostEffects
    for p in pes:
        if p.LocalName == "Fog" and mood.get("haze"):
            p.Shown = p.On = True
            p.SetParameter("strength", float(mood["haze"]))
            if mood.get("fog_color"):
                p.SetParameter("color", Rhino.Display.Color4f(*rc.hex_rgb(mood["fog_color"]), 1.0))
        elif p.LocalName == "Depth of field":
            p.Shown = p.On = bool(mood.get("dof"))
        elif p.LocalName == "Filmic":
            pes.SetSelectedPostEffect(Rhino.Render.PostEffects.PostEffectType.ToneMapping, p.Id)


def _materials(doc, plan):
    made = {}
    for key, pbr in plan.items():
        m = Rhino.DocObjects.Material()
        m.Name = f"3body-render {key}"
        m.ToPhysicallyBased()
        pb = m.PhysicallyBased
        r, g, b = rc.hex_rgb(pbr["base_color"])
        pb.BaseColor = Rhino.Display.Color4f(r, g, b, 1)
        pb.Roughness, pb.Metallic = pbr["roughness"], pbr.get("metallic", 0.0)
        if pbr.get("transmission"):
            pb.Opacity, pb.OpacityIOR = 1 - pbr["transmission"], pbr.get("ior", 1.5)
        made[key] = Rhino.Render.RenderMaterial.FromMaterial(m, doc)  # CreateBasicMaterial drops the PBR colour
        doc.RenderMaterials.Add(made[key])
    by_id = {id(v): k for k, v in plan.items()}
    mapped = set()
    for layer in doc.Layers:
        pbr = rc.material_for_layer(plan, layer.FullPath)
        if pbr is not None:  # no mapping: the layer and its objects keep their own Rhino materials
            layer.RenderMaterial = made[by_id[id(pbr)]]
            mapped.add(layer.Index)
    for o in doc.Objects:
        if o.Attributes.LayerIndex in mapped and o.Attributes.MaterialSource != Rhino.DocObjects.ObjectMaterialSource.MaterialFromLayer:
            o.Attributes.MaterialSource = Rhino.DocObjects.ObjectMaterialSource.MaterialFromLayer
            o.CommitChanges()


def _samples(n):
    try:
        import clr
        clr.AddReference("RhinoCyclesCore")
        import RhinoCyclesCore
        s = RhinoCyclesCore.Core.RcCore.It.AllSettings
        old, s.Samples = s.Samples, n
        return lambda: setattr(s, "Samples", old)
    except Exception:
        return lambda: None


def _device():
    """The Rhino Cycles render device. The owner rule is GPU always; a CPU device gets a warning in the trace."""
    try:
        import clr
        clr.AddReference("RhinoCyclesCore")
        import RhinoCyclesCore
        d = RhinoCyclesCore.Core.RcCore.It.AllSettings.RenderDevice
        name, kind = str(d.Name), str(d.Type)
        gpu = kind.upper() in ("CUDA", "OPTIX", "HIP", "ONEAPI", "METAL", "OPENCL")
        out = {"device": "GPU" if gpu else "CPU", "compute_type": kind, "device_name": name}
        if not gpu:
            out["gpu_warning"] = "Rhino Cycles uses the CPU; set the GPU in Options > Cycles"
        return out
    except Exception as e:
        return {"device": "unknown", "gpu_warning": f"cannot read the Rhino Cycles device: {e}"}


def _log(trace, seconds, png):
    """One usage-log event per image. Never breaks a render; the check needs PIL, which Rhino may lack."""
    try:
        try:
            import render_check
            check = render_check.check(png, trace)
        except Exception:
            check = None
        metrics.log_render(trace, seconds, check)
    except Exception:
        pass


def run(spec_path, doc, import_model=True):
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    bad = rs.check(spec)
    if bad:
        raise ValueError("render_spec faults:\n" + "\n".join(bad))
    data = rs.load_data(project=spec.get("project"))  # tune.py look fields live in project.data
    spec = rs.normalize(spec, data)
    if spec["engine"] != "rhino":
        raise ValueError("backend_rhino renders engine 'rhino' only")
    if import_model:
        _import(doc, spec["model"])
    for o in doc.Objects:
        if o.ObjectType == Rhino.DocObjects.ObjectType.ClipPlane:
            doc.Objects.Hide(o, True)
    size = (spec["output"]["width"], spec["output"]["height"])
    rset = doc.RenderSettings
    rset.UseViewportSize, rset.ImageSize = False, System.Drawing.Size(*size)
    doc.RenderSettings = rset
    mood = rc.lights(spec, data)
    made = _scene(doc, spec, data)
    _lights(doc, mood)
    _atmosphere(doc, mood)
    _materials(doc, rc.material_plan(spec, data))
    restore = _samples(SAMPLES[spec["quality"]])
    device = _device()
    out =Path(spec["output"]["dir"])
    out.mkdir(parents=True, exist_ok=True)
    named, view, results = _named_views(spec["model"]), doc.Views.ActiveView, []
    ground = _ground(doc, (spec.get("scene") or {}).get("ground_layers", []))
    try:
        for v in spec["views"]:
            t0 = time.perf_counter()
            frame = _camera(v, named, size[0] / size[1], ground)
            _apply_camera(view, frame)
            view.Redraw()
            png = out / f"{v['name']}.{spec['output']['format']}"
            Rhino.RhinoApp.RunScript("_-Render", False)
            Rhino.RhinoApp.RunScript(f'_-SaveRenderWindowAs "{png}"', False)
            Rhino.RhinoApp.RunScript("_-CloseRenderWindow", False)
            seconds = time.perf_counter() - t0
            t = rc.trace(spec, Rhino.RhinoApp.Version.ToString(),
                         {"view": v["name"], "samples": SAMPLES[spec["quality"]], "seconds": round(seconds, 3), "frame": frame, "light": mood, "image": str(png), "scene": made,
                          "vertical_drift_px": _vertical_drift(view, frame, size), "image_exists": png.is_file(), **device})
            (out / f"{v['name']}.trace.json").write_text(json.dumps(t, indent=1, ensure_ascii=False), encoding="utf-8")
            results.append(t)
            _log(t, seconds, png)
    finally:
        restore()
    return results


if __name__ == "__main__" and os.environ.get("RENDER_SPEC"):
    import scriptcontext
    traces = run(os.environ["RENDER_SPEC"], scriptcontext.doc)
