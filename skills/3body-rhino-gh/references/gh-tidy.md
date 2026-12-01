# 3BODY GH Tidy

## 1. Basic principles

1. **Design the flow to read left to right.** Start with the frequently edited parameters, pass them to small modules by function, then put significant outputs on the right side of the flow. Align the main pins when space allows. Reduce backward wires, wires crossing several groups, and excess empty space.
2. **One editable value per intent.** Put sliders, toggles, choices and source panels on the left of the work area with clear names and units. Existing controls may be moved. If a value must be shown again in a module, use a named relay or a read-only panel fed by the same source. Keep bounds, steps, values, types, Rhino references and data order.
3. **Building and simulation get their own lanes.** Group roof, walls, structure, access and foundation semantically. Arrange Karamba, Ladybug, acoustics and other analyses in a simulation lane with explicit inputs from the building geometry. Choose separation within one canvas or across files according to the project mandate.
4. **One Rhino display controller.** Make building or simulation mode exclusive when geometry overlaps. Check the preview of active components, Custom Preview, other GH documents and baked objects. Keep the data sources for analysis even when preview is off. Use clear bake layer names and report when a re-bake is needed.
5. **Color shows role.** Use light blue for inputs, soft cool colors for processing, and orange for the final results that are used, for example final geometry, check numbers, or diagrams. Use small groups with short titles. Cross-module relays may be given a DATA name that explains the content. Large groups help only when the title and boundary are still readable.
6. **Prove function and form.** Use the owner's chosen example canvas to understand scale, row rhythm and density. Compare the number of component overlaps, wire direction, length percentiles and solver results. Review the overview and a capture of each part at a zoom where labels are readable.

## 2. Mistakes made in SPA 5 and their root causes (do not repeat)
| Mistake (rejected by the owner) | Root cause |
|---|---|
| Lanes per group stacked top-bottom (28-41 wide bands) | Optimized "one group = one lane" without checking reading direction; the owner's groups depend on each other so there is always a long backward wire |
| Stages + large sparse boxes, spaghetti wires | Cut the depth axis mechanically (140 nodes/stage) without functional meaning; boxes with little content |
| One flow of 947 nodes with no groups | Removed structure to lower the metric; machine-readable, not human-readable |
| Category bands + nodes not aligned to pins | Node height computed from the top edge, not from the pin; slanted wires even when the order is right |
| Category group titles covering nodes | Top padding did not account for the group title font size |
| Report said "image attached" when none existed | Wrote the claim before checking the attachment |
Shared root: (a) no agreed **definition of done** before building; (b) 5 different patterns were tried directly in the owner's file, each new one rejected; (c) **the owner's reference (Desain Gereja 2.gh) was opened only after being reprimanded**; (d) metrics were used in place of sight; (e) bad measurement results (wires >3000 went up) were reported late.

## 3. Working procedure

1. **Define the result to be checked.** Identify the main controls, the outputs the user must find, the simulation modules, the preview path, the values that must match, and the active document. Match against the reference before changing the layout. For a project already in progress, prefer local tidying that gives readable benefit.
2. **Take a baseline from the document in use.** Keep a backup that can be opened, record the component count and GUIDs, port connections by order, data trees, preview settings, errors, warnings and representative results. Save a before capture. Use a test copy opened through `GH_DocumentIO.Open` without adding it to the DocumentServer when tabs and preview must be preserved.
3. **Build one module, look at the result, then continue.** Match each node's ownership to one main function group. Arrange left to right following the wires. Values from other modules enter through a port or a named relay. Split large groups when a real functional boundary exists. Avoid column gaps that are too wide just to avoid one crossing.
4. **Keep the data and display contract.** Separate algorithm, archiving or deletion changes from the layout stage if those changes are needed. Move settings, do not duplicate independent controls. Keep `item/list/tree` access, Graft/Flatten, branches, source order and GUIDs. Use faint wires only for long paths that remain easy to trace. One wire style applies to all sources on an input.
5. **Verify from the saved file.** Reopen the copy, run the solver, then compare the port network, control values, main outputs and preview status. Check component box overlap separately from the group wrapper. Measure wires through the input and output grips. Component overlap target is 0. Report backward paths and labels that still collide if any remain.
6. **Apply to the document the owner meant.** On the active document, protect tabs and user changes. Apply the positions and formats already tested, recheck, and save according to the mandate. Report the file name, measured results and captures that were opened.

## 4. Technical traps (already happened)
- `Attributes.Bounds` is read before Pivot is changed; after changing Pivot call `ExpireLayout()`/`PerformLayout()` before reading Bounds again. Move the Pivot by the difference from `Bounds.X/Y`.
- Compare .NET objects by `InstanceGuid`, not `is`/`==` (fails silently).
- No `time.sleep` in MCP scripts (blocks the solver, timeout). Globals do not persist between calls: keep the script in a file, `exec(open(path).read())`. Overlap checks are O(n²) on >1000 objects: sort by x, break the inner loop early.
- `GH_Document.EnableSolutions` can become False by itself (solver idle, SolutionState PreProcess): set True then `NewSolution(True)`.
- The NickName of Karamba components can revert to the default name (Assemble, Analyse, React) after document operations: restore via GUID, then compute the layout (width changes).
- `Params.Input[:2]` and `Params.Output[-1]` are not supported: use `list(...)` and explicit indexes.
- Wire enum: `from Grasshopper.Kernel import GH_ParamWireDisplay`. Color `Color.FromArgb(a,r,g,b)`.
- Copied components: `ComponentServer.EmitObject` + `GH_LooseChunk` + `NewInstanceGuid()` on the component AND all params, otherwise "same key already added".
- Slider: `System.Decimal(n)`. A floating param shows only the icon: `IconDisplayMode=name`.
- After moving a node from another group, `RemoveObject(guid)` in the old group.
- A Point param that is "unset" (-1.23E308) is often a REFERENCE to a Rhino object (`GH_Point.ReferenceID`): do not Clear/Append. Recovery: open the saved file, read `ReferenceID`, `LoadGeometry`.
- A locked component (`Locked`) upstream kills the chain: check when a result suddenly becomes 0.
- Two GH documents with the same path open at once stack previews: check `Instances.DocumentServer`.
- Karamba: different paths ({0;0} vs {0;0;0}) create several models: Flatten before Assemble. A MeshLoad Vec is in the face's local axis: for a sloped roof use PointLoad on vertices (tributary area x q). The ModelBeam `Volume()` cannot be used: length x section A.
- Changing the owner's slider/toggle without tracing the upstream-downstream chain is forbidden: trace first or revert.

## 5. Design pattern "free control points" (SPA 5 roof)
Control points MUST be separate from the curve and the pattern: the curve form comes from the ORIGINAL points; free point = Move(original point, Vector XYZ from sliders); `Replace Items` only in the branch that gives vertices to the slab; verify with the slab's vertex coordinates, not the bounding box.

## SPA 5 test result (2026-11-24): number of rows
13 category bands (1 band per category) = height 21.255, much empty space, 12 backward wires. Merged into 5 rows (TAPAK+SIMULASI+ATAP | STRUKTUR+LANTAI+BASEMENT+PONDASI | RAMP+KARAMBA general+ORPHANS | KARAMBA 1+2 | KARAMBA 3): height 11.042, wires >3000 fell 189 -> 143, backward wires 19. The order of categories within a row = dependency order (Karamba 1 before 3). Categories are sequential within one row; subgroups start after the end of their source.
