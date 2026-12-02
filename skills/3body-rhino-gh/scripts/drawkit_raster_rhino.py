"""drawkit_raster port: the only raster code that touches RhinoCommon (temporary view, display modes, capture, sun)."""
import datetime
import math

import docstd
from drawkit_raster import merge_alpha, with_alpha


class RhinoRaster(docstd.RhinoPort):
    """The only raster code that touches RhinoCommon: a temporary floating view, display modes, ViewCapture.
    `layers` are the model layers the vector drawing was made from; only they (and their parents) show in a pass."""
    def __init__(self, doc, layers=()):
        super().__init__(doc)
        self.layers = list(layers)

    def _isolate(self):
        """Show only the drawn model layers; returns the undo call."""
        keep = {p for path in self.layers for p in ("::".join(path.split("::")[:i + 1]) for i in range(len(path.split("::"))))}
        old, hidden = {}, []
        for layer in self.doc.Layers:
            if not layer.IsDeleted:
                old[layer.Index] = layer.IsVisible
                layer.IsVisible = layer.FullPath in keep
        bad = (self.rh.DocObjects.ObjectType.TextDot, self.rh.DocObjects.ObjectType.Annotation)     # notes are not geometry
        for o in self._objects():
            if o.ObjectType in bad and not o.IsHidden and self.doc.Objects.Hide(o, True):
                hidden.append(o.Id)

        def undo():
            for oid in hidden:
                self.doc.Objects.Show(oid, True)
            for i, v in old.items():
                self.doc.Layers[i].IsVisible = v
        return undo

    def _objects(self):
        """Every object, also on hidden and locked layers (the default enumerator skips those)."""
        e = self.rh.DocObjects.ObjectEnumeratorSettings()
        e.HiddenObjects = e.LockedObjects = e.NormalObjects = True
        return self.doc.Objects.GetObjectList(e)

    def unit_mm(self):
        return self.rh.RhinoMath.UnitScale(self.doc.ModelUnitSystem, self.rh.UnitSystem.Millimeters)

    def sun_location(self):
        a = self.doc.EarthAnchorPoint
        lat, lon = a.EarthBasepointLatitude, a.EarthBasepointLongitude
        ok = abs(lat) <= 90 and abs(lon) <= 180 and (lat or lon)       # an unset anchor holds -1.2e308
        return (lat, lon) if ok else None

    def restore_sun(self):
        """Rhino ties the sun's place to the document's earth anchor: put the anchor back as it was."""
        if hasattr(self, "_anchor"):
            a = self.doc.EarthAnchorPoint
            a.EarthBasepointLatitude, a.EarthBasepointLongitude = self._anchor
            self.doc.EarthAnchorPoint = a
            del self._anchor

    def set_sun(self, when, lat, lon, utc_offset=0):
        sun = self.doc.Lights.Sun
        a = self.doc.EarthAnchorPoint
        self._anchor = getattr(self, "_anchor", (a.EarthBasepointLatitude, a.EarthBasepointLongitude))
        sun.Latitude, sun.Longitude, sun.TimeZone = lat, lon, float(utc_offset)
        import System
        sun.SetDateTime(System.DateTime(when.year, when.month, when.day, when.hour, when.minute, 0), System.DateTimeKind.Local)
        sun.Enabled = True

    def materials_of(self, keys):
        """{key: [object ids]} for objects whose layer, name or material name is one of the keys."""
        found = {k: [] for k in keys}
        for o in self._objects():
            a = o.Attributes
            if self.layers and self.doc.Layers[a.LayerIndex].FullPath not in self.layers:
                continue
            mat = o.GetMaterial(True)
            for name in (a.Name, self.doc.Layers[a.LayerIndex].Name, mat.Name if mat else None):
                if name in found:
                    found[name].append(o.Id)
        return found

    def _view(self, cam, px):
        import System
        rh, g = self.rh, self.rh.Geometry
        view = self.doc.Views.Add("3body-raster", rh.Display.DefinedViewportProjection.Perspective,
                                  System.Drawing.Rectangle(0, 0, px[0], px[1]), True)
        vp = view.ActiveViewport
        for _ in range(3):                              # the window frame eats pixels: grow the window until the client area is px
            r, c = view.Size, vp.Size
            view.Size = System.Drawing.Size(px[0] + r.Width - c.Width, px[1] + r.Height - c.Height)
        if abs(vp.Size.Width / vp.Size.Height - px[0] / px[1]) > 0.002:
            raise RuntimeError("viewport is %sx%s, wanted the proportions of %sx%s" % (vp.Size.Width, vp.Size.Height, px[0], px[1]))
        vi = rh.DocObjects.ViewportInfo(vp)
        if cam["kind"] == "parallel":
            vi.ChangeToParallelProjection(True)
        vi.SetCameraLocation(g.Point3d(*cam["location"]))
        vi.SetCameraDirection(g.Vector3d(*[b - a for a, b in zip(cam["location"], cam["target"])]))
        vi.SetCameraUp(g.Vector3d(*cam["up"]))
        w, hh, near = cam["width"], cam["height"], cam["near"] or 0.01
        k = 1.0 if cam["kind"] == "parallel" else near / math.dist(cam["location"], cam["target"])
        vi.SetFrustum(-w / 2 * k, w / 2 * k, -hh / 2 * k, hh / 2 * k, near, cam["far"])
        vp.SetViewProjection(vi, True)
        return view, vp

    def screen_px(self, cam, px, points):
        """Rhino's own pixel of each model point in the capture viewport (independent of project())."""
        view, vp = self._view(cam, px)
        try:
            to_screen = vp.GetTransform(self.rh.DocObjects.CoordinateSystem.World, self.rh.DocObjects.CoordinateSystem.Screen)
            size = vp.Size
            out = []
            for p in points:
                q = to_screen * self.rh.Geometry.Point3d(*p)
                out.append([q.X / size.Width * px[0], q.Y / size.Height * px[1]])
            return out
        finally:
            view.Close()

    def _bytes(self, bmp, data=None):
        """BGRA bytes of a Bitmap, or write `data` back into a new one."""
        import System
        rect = System.Drawing.Rectangle(0, 0, bmp.Width, bmp.Height)
        fmt = System.Drawing.Imaging.PixelFormat.Format32bppArgb
        bd = bmp.LockBits(rect, System.Drawing.Imaging.ImageLockMode.ReadWrite, fmt)
        try:
            n = bd.Stride * bmp.Height
            if data is None:
                raw = System.Array.CreateInstance(System.Byte, n)
                System.Runtime.InteropServices.Marshal.Copy(bd.Scan0, raw, 0, n)
                return bytes(raw)
            System.Runtime.InteropServices.Marshal.Copy(System.Array[System.Byte](data), 0, bd.Scan0, n)
        finally:
            bmp.UnlockBits(bd)

    def capture(self, cam, px, cfg, out, members=None):
        """One PNG with alpha: the mode drawn on white and on black, merged; depth from the z-buffer."""
        import System
        rh = self.rh
        view, vp = self._view(cam, px)
        undo = [self._isolate()] if self.layers else []
        try:
            mode = rh.Display.DisplayModeDescription.FindByName(cfg["mode"])
            if mode is None:
                raise ValueError("Rhino has no display mode named " + repr(cfg["mode"]))
            vp.DisplayMode = mode
            self.doc.Lights.Sun.Enabled = bool(cfg.get("sun"))      # only the shadow pass casts the sun's shadows
            if members is not None:
                undo += self._paint(members, cfg)
            size = System.Drawing.Size(px[0], px[1])
            shots = []
            for fill in (System.Drawing.Color.White, System.Drawing.Color.Black):
                attr = mode.DisplayAttributes              # a snapshot: edits never reach the mode
                attr.SetFill(fill)
                shots.append(self._bytes(view.CaptureToBitmap(size, attr)))
            cover = merge_alpha(*shots)
            if cfg.get("depth_buffer"):
                z = rh.Display.ZBufferCapture(vp)
                z.SetDisplayMode(mode.Id)
                for show in (z.ShowCurves, z.ShowIsocurves, z.ShowMeshWires, z.ShowAnnotations, z.ShowPoints, z.ShowText):
                    show(False)                         # surfaces only, no wires in the grey
                bmp = z.GrayscaleDib()
                cover = with_alpha(self._bytes(bmp), cover)
            else:
                bmp = view.CaptureToBitmap(size, mode)
            self._bytes(bmp, cover)
            bmp.Save(out, System.Drawing.Imaging.ImageFormat.Png)
        finally:
            for restore in undo:
                restore()
            view.Close()

    def _paint(self, members, cfg):
        """Objects of the class glow white, all others black (emission only, so Shaded draws a flat colour); returns undo calls."""
        import System
        rh = self.rh
        ids = {i for v in members.values() for i in v}
        index = {}
        for key, rgb in (("on", cfg["on"]), ("off", cfg["off"])):
            m = rh.DocObjects.Material()
            m.DiffuseColor, m.EmissionColor = System.Drawing.Color.Black, System.Drawing.Color.FromArgb(*rgb)
            index[key] = self.doc.Materials.Add(m)
        undo = []
        for o in self._objects():
            a = o.Attributes
            if self.layers and self.doc.Layers[a.LayerIndex].FullPath not in self.layers:
                continue
            old = (a.MaterialSource, a.MaterialIndex)
            a.MaterialSource = rh.DocObjects.ObjectMaterialSource.MaterialFromObject
            a.MaterialIndex = index["on" if o.Id in ids else "off"]
            self.doc.Objects.ModifyAttributes(o, a, True)
            undo.append(lambda o=o, old=old: self._restore(o, old))
        return undo

    def _restore(self, o, old):
        a = o.Attributes
        a.MaterialSource, a.MaterialIndex = old
        self.doc.Objects.ModifyAttributes(o, a, True)
