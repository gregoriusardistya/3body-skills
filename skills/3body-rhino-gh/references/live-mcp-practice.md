# Live Rhino MCP practice (field-tested, 2026-11)

Rules learned on live multi-building studio models. They override the generic code rules when a script runs through the live MCP rather than being pasted by the user.

## 1. The runtime
- Tool: `mcp__rhino__run_python`. The parameter is `script` (not `code`).
- The document is `__rhino_doc__`. `scriptcontext` / `sc` is NOT defined there. (`sc.doc` stays correct for GHPython and the Script Editor.)
- The only output channel is `print`. Return values are ignored.
- **Silent failure:** if any exception escapes, the payload comes back EMPTY, even when an earlier `print` already ran. Pattern:

```python
import Rhino, Rhino.Geometry as RG
doc = __rhino_doc__
out = []
for ob in doc.Objects.GetObjectList(Rhino.DocObjects.ObjectEnumeratorSettings()):
    try:
        g = ob.Geometry            # can be None
        b = g.GetBoundingBox(True)
        out.append((str(ob.Id)[:8], round(b.Min.X,1)))
    except Exception as e:
        out.append(("ERR", str(e)[:60]))
print(out[:20])                    # print ONCE, capped
```

- .NET collections: wrap in `list(...)` before slicing.
- Skip deleted layers with `layer.IsDeleted`. Read visibility through `layer.IsVisible` and `ob.IsHidden`.

## 2. Respect the user's live session
- The owner may be in the middle of a command. Echoed prompts such as "Center of rotation…" mean a command is running. Do not change the selection, run commands, or save while that is happening.
- Never `save_doc` and never save `.gh` without an explicit yes in chat.
- Be non-destructive: put new options on a new layer named for what it holds (1-3 words, no date). Hide superseded geometry under an archive layer instead of deleting it.

## 3. Site constraints come before form (GSB / KDB)
1. **Identify the correct curve.** A site can carry several closed curves: the site boundary, the GSB (setback line) and local terrace pockets. Inventory the closed curves with bbox, length and z. The GSB is the one inset a uniform 3–5 m from the site boundary. A local pocket is not the GSB. Confirm with the owner if two candidates exist.
2. **Signed margin test:** flatten a copy (`Translate(0,0,-z)`), then:

```python
def margin(crv, x, y):
    P = RG.Point3d(x, y, 0); ok, t = crv.ClosestPoint(P)
    d = P.DistanceTo(crv.PointAt(t))
    inside = crv.Contains(P, RG.Plane.WorldXY, 0.01) == RG.PointContainment.Inside
    return d if inside else -d
```

   Sample the whole footprint perimeter, not only the corners, because GSB lines are rarely convex.
3. **Test the roof, not only the walls.** Overhangs count. Required: min margin ≥ 0 for the roof edge (≥ 0.5 m preferred).
4. **Feasibility sweep:** to place a footprint, grid-search dx/dy (and rotation) and keep the best min margin. If nothing reaches ≥ 0, the footprint itself must change. That is a design decision for the owner, not something to hide.
5. To get the usable depth per x, intersect vertical lines with the GSB (`Intersection.CurveCurve`).
6. Check the KDB (footprint area divided by site area) whenever masses are added.

## 4. Intent → 3D flow
1. Translate the owner's words into measurable rules: span, capacity → area, roof angle, overhang, material, hierarchy ("not dominant" → max height below the church eave/ridge).
2. Read the existing model: layers, bboxes, the axes and datum of the main building.
3. Check constraints (GSB, contours, clashes) BEFORE modelling.
4. Model on a new layer, with each module as a block where it repeats.
5. Verify: re-measure the margins, check clashes, and take a capture.
6. Report numbers plus the capture. Log the decision.

## 5. Geometry recipes
- **Folded plate (planar facets):** for each bay, put ridge points at alternating heights (hi = eave + tan(α1)·w/2, lo = eave + tan(α2)·w/2) and triangulate each quad into 2 planar triangles (`Brep.CreateFromCornerPoints(a,b,c,tol)`), then join. Real folds come from the alternation, not from a smooth loft.
- **Nested block editing:** edit the definition with `doc.InstanceDefinitions.ModifyGeometry(idx, geoms, attrs)`. To vary a single instance, duplicate the definition under a new name ("…_B") first.

## 6. Verification captures
- `get_viewport_image` with the default size only; large sizes overflow the context.
- Use one capture per change: before and after.

## 7. Efficiency (owner rule 2026-11-16)
- Main session (Opus) writes a spec of 15 lines or fewer; a Sonnet agent executes; Haiku does inventories. Verify with ONE batched margin script and ONE default-size capture.
- `zoom_to_layer` on a parent layer whose geometry sits only on sublayers returns "nothing to show". Zoom to a leaf sublayer instead.
- Agents should not call `get_viewport_image` with a custom size; leave capture to the main session.
- Measure the program bbox yourself in the spec. If the agent re-measures and gets a different set (labels or route lines far away), it should exclude by distance and report the difference.
- Reshape lever: a uniform XY scale about the bbox centre keeps the axis/datum and turned a 0.63 m margin into a passing roof margin at s 0.91.
- **Before moving a mass to fix GSB, check its attachments and the latest drawing set.** SPA5 lesson: GKP v3 was shifted 12.5/18.75 m, but the ramps, plaza, lift levels (+3.00/+6.85) and labels stayed, so the roof floated off its access. The KAT7 sheet already showed the GKP ROTATED onto the GSB diagonal. Always (1) list every object tied to the mass (ramps, stairs, plaza pads, text dots), (2) compare against the latest submitted sheets/Euler variant, (3) prefer rotating within the site's axis family over a translate that breaks the circulation.
- Check floor area against Euler: sum the up-facing slab faces per z level (AreaMassProperties), not the bbox.
- **Never GSB-test a rotated mass by its axis-aligned bbox.** SPA5: the bbox showed an 8.6 m crossing, but the real 50.8° hull was only 3.5 cm out. Measure the dominant edge angle first and test the hull, or a rectangle in the mass's own plane. Fix a small crossing by sliding along the inward normal of the offending edge, not by shrinking.
- **Set visibility explicitly at the start of every build**: list which layers must be visible and which hidden. SPA5: rejected gable models reappeared mid-run, and the owner judged the work by what was on screen.
- **Stop a delegated agent as soon as its brief is found wrong** (TaskStop). Don't let it finish a wrong design.
- **Captures over about 50k chars fail** if the viewport is large. Decode the saved base64 to a JPG (watch for escaped `\u002B` and `\/`). If the image is still rejected, say so and ask the owner to check visually.

- **Agent briefs must state decision rules for every likely stop** (no fit → what to relax, in which order). Prior split-level massing studies took 4 resume rounds because each failure needed a fresh decision.
- **The doc can revert under you** (reopened or autosave): at the start of each agent run, check `doc.Path`, `doc.Modified` and that the expected layers exist. Record the rebuild recipe (vectors, dims) in memory so a revert costs one run.
- **Feasibility before build:** a quick packing/annealing check of depth versus available GSB width saves a wrong build. Report the binding dimension in metres.

## 8. Known defects of the RhinoAI router MCP (2026-11-16) and MONGE (`monge.tblib`)
See `3BODY LABS/Monge/BLUEPRINT.md`. In short:
- empty payload on exception;
- print-only output;
- base64 captures overflow the context;
- leaked output from earlier scripts;
- hidden objects silently skipped by `GetObjectList` (use `ObjectEnumeratorSettings` with HiddenObjects=True);
- no doc guard, transactions, jobs or locks.

**MONGE (`tblib.py`) is shipped and tested (`tests/run_tests.py`).** Load it at the top of any `mcp__rhino__run_python` call:
```python
import os
exec(open(os.environ.get("MONGE_TBLIB", "Monge/src/monge/tblib.py"), encoding="utf-8").read())
run_safe(lambda: {
    "guard": guard(["Site::GSB"]),
    "inv": inv(include_hidden=True),
})
```
Use `tblib` functions (`run_safe`, `guard`, `inv`, `vis`, `cap`, `supersede`, `uv`, `hull`, `margin`, `place`, `terrain`, `earth`, `areas`, `kdb`, `verify`) instead of hand-rolling boilerplate per agent run.
- **Child-layer lock (1 Dec 2026):** `layer.IsLocked = True` alone is lost on save; also call `layer.SetPersistentLocking(True)`, then verify by reopening the file (`RhinoDoc.OpenHeadless`).

## 9. Grasshopper + Karamba3D through the live MCP (folded-shell structure sheet, 2026-11-17)
Lessons #21-#32 in `LESSONS.md`. Recipes that worked (all via `run_python` in a spawned slot, never the owner's Rhino):
- **Open a big model safely:** `spawn_slot` then `open_doc(path, clearFirst=true)` (222 MB opened in one call). Work in the spawned slot; the owner's session stays untouched. Never `save_doc` over the source.
- **Load a .gh without a canvas file tool:** `io = GH_DocumentIO(); io.Open(path); doc = io.Document; Grasshopper.Instances.DocumentServer.AddDocument(doc)`. Save a COPY with `GH_DocumentIO(doc).SaveQuiet(newpath)`; the original stays as is.
- **Place components by code:** `srv.EmitObject(guid)` (guid from `ComponentServer.ObjectProxies`, match by prefix and `not Obsolete`), `doc.AddObject(obj, False, count)`, set `obj.Attributes.Pivot`. Karamba components only get their full input list AFTER `AddObject`.
- **Multi-mode Karamba components** (Loads, others): `obj.EvalUnits` / `obj.SwitchUnit(unit)`. Loads modes: Gravity, Point, PointDisplacement, InitialStrain, Temperature, MeshLoad -Const., MeshLoad -Variable. Set persistent data AFTER switching.
- **Python 3 script component:** `EmitObject("719467e6-7cf5-4848-99b0-c5dd57e5442c")`, unregister default params, `CreateParameter(GH_ParameterSide.Input/Output, idx)` + `Params.RegisterInputParam/OutputParam`, FIRST output must be a dummy `out`, then `OnParametersChanged()` and `SetSource(code)`.
- **Persistent data:** `p.PersistentData.Clear(); p.AddPersistentData(GH_Number/GH_Integer/GH_String/GH_Boolean/GH_Vector(...))`. Wire with `dst.AddSource(src_param)`; sliders are their own param.
- **Karamba rules:** (1) trial limit 20 beams / 50 shells per model (#21); (2) Support: use `Dofs` list, Ct/Cr are spring stiffness (#22); (3) Flatten Assemble inputs (#23); (4) sloped shells: nodal point loads, not MeshLoad (#24); (5) map LC number to the index in `LCNames` (#25); (6) one `Reaction Forces` component per load case; (7) `Locked = True` on a chain you want kept but inactive; (8) check each LC reaction sum against a hand calc before trusting any picture.
- **Karamba units:** metres in, kg out (mass of a 1567 kN bay printed 156 693 kg). Cross-section sizes and shell thickness are in cm. MaxDisp is cm.
- **Pick components by type + pivot, never by NickName** (Karamba views reset NickName) (#27).
- **Capture recipe (replaces the router image tool):**
```python
cv = Grasshopper.Instances.ActiveCanvas; cv.Document = d          # previews only draw for the active doc
d.NewSolution(True)
v = __rhino_doc__.Views.ActiveView; vp = v.ActiveViewport
vp.ChangeToPerspectiveProjection(True, 35); vp.SetCameraLocations(RG.Point3d(*tgt), RG.Point3d(*loc))
v.Redraw(); v.CaptureToBitmap(System.Drawing.Size(1600, 900), True, True, True).Save(png_path)   # then Read the PNG
```
  If the scratch doc is only a copy, delete its objects first so the clip planes fit the model (#27c). Hide other previews with `o.Hidden = True`; Karamba draws from the last view component of a chain.
- **Build scripts live in the project folder** (`gh_build.py`, `gh_geometry*.py`) and are idempotent (remove the old group, rebuild), so a fix is one re-run.

- **Karamba Educational after a corrupt package install (2026-11-25):** the already-running process can retain a public-key validation error after restoring the vendor files and fetching Educational from Cloud Zoo. Verify the exact loaded package/runtime, back up and restore the files from that vendor build, then run `Karamba3DGetLicense` before Grasshopper in a fresh Rhino process. Verify Analyse model and displacement output plus downstream Reaction Forces. Preserve the owner's unsaved documents by opening the project read-only in the test session.

- **Karamba by code (2026-12-01, lesson #175):** an emitted Cross-sections component defaults to the "I" profile: call `SwitchUnit("Trapezoid",False,False)` and verify `elem.crosec` type and area per element Id. `SwitchUnit` resets the NickName. `MeshLoad -Const.` vectors follow the mesh face local axes (rotate them on sloped faces). Verify sum Fx/Fy ~ 0 and sum Fz against hand loads (<=5%). Hide previews of every analysis node (supports, loads, assemble) when the canvas uses view switching.

- GH by code: after changing a component input's PersistentData call `param.ExpireSolution(False)` (expiring the component alone left Karamba results unchanged), then `doc.NewSolution(False)`. Dispatch/Sift with a flat pattern needs a flattened list (a branched list silently sends everything one way). Text Tag/results gated by view must be checked with that view selected.

- GH layer view: Value List `CheckList` + per gate `Member Index(Set=view numbers, Member=list) -> Mass Addition -> Larger Than 0` lets many views show at once. Heavy branches are switched off by Sift Pattern right before Pipe/Contour (native comps skip nulls; Expression errors on them). Pick `Pipe` by Surface/Freeform GUID adeadd58-4e28-46ed-853a-b590507d892e. Karamba Beam Forces paths are {0;modelElementIndex} including shells; Shell Forces paths are {0;elem;face}.

## Layouts and section drawings (seen live, Rhino 8.37)
- While a layout is active, new objects go to its page space whatever their attributes say, and closing the page deletes them. Activate a model view before adding.
- `ObjectTable` iteration skips objects on switched-off layers; enumerate with `ObjectEnumeratorSettings`.
- `_-Open` through run_command reports `rhino_closed` although the file opens; list_slots re-adopts the process. `open_doc` only imports.

- No `mcp__rhino__*` tools? Monge's Rhino plugin listens on 127.0.0.1:7731 (JSON-RPC, token from monge.security.read_session_token). tools/call `exec_python` returns the script's `result` variable (prints are lost); its UI dispatcher times out at 30 s but the script keeps running, so re-read state instead of re-running. Use a minimal JSON-RPC TCP client helper.

- GH canvas capture with the editor hidden: `canvas.GenerateHiResImageTile(GH_Viewport, Color)`; DrawToBitmap and GetCanvasScreenBuffer return blank. `doc.Objects.Count` includes deleted (undo) objects.
- 2026-12-07 GH: duplicate AddSource on one param is ignored; pick repeated values via List Item with an index list.

## 10. Production failure guards (Rhino 8 / Monge MCP)
- **Runtime & slot pre-check:** Run `list_slots` and a lightweight ping before scripts importing `System` or `Grasshopper`; if a slot vanished or Rhino closed, re-list instead of retrying blindly.
- **Visibility & file-audit guard:** `doc.Objects` iteration skips hidden layers; audit counts via `File3dm.Read` or `ObjectEnumeratorSettings(HiddenObjects=True)`. Before Make2D or GLB export, explicitly turn on required structural/roof and ground-contour layers (using `rs.LayerVisible` so state commits) and verify exported counts.
- **Boolean reliability:** Check `SolidOrientation` and `Flip()` on reflected solids before `CreateBooleanDifference`; extend cutters strictly past both target faces; verify success by removed volume > 0, not merely non-empty output.
- **UI-thread freeze guard:** Never execute large nested search/optimization loops inside Rhino MCP; export site/geometry metrics to JSON, solve externally in Python, and write back only the resulting geometry.
- **Read-only owner file protection:** Never save or overwrite the user's open `.3dm` without explicit approval; run heavy extractions on a read-only copy or isolated slot.
