# Command & API Catalog — Rhino 8 + Grasshopper

> 107+ commands and API methods organized by domain.
> Each entry has a description, key notes, where to find it, and an architectural use.

---

## UI & Workflow

**`CommandHistory`** — Command-line version of CommandHistory for text-based option access.
  - *Key note:* Adding a hyphen before the command name bypasses dialog windows.
  - *Where:* Command Line
  - *Architectural use:* Tracks the sequence of commands used during a complex architectural design session.

**`3View`** — Configures workspace with three viewports.
  - *Where:* Toolbar: Viewport Layout; Menu: View > Viewport Layout.
  - *Architectural use:* Helps visualize the design from three different viewpoints at the same time.

**`4View`** — Configures workspace with four viewports.
  - *Key note:* Rhino 8 adds First Angle Projection option.
  - *Where:* Toolbar: Viewport Layout; Menu: View > Viewport Layout.
  - *Architectural use:* Standard architectural visualization (Top, Front, Right, Perspective).

**`AutoAlignCPlane`** — Auto-aligns construction plane based on surface under cursor.
  - *Where:* Status bar; Toolbar: CPlanes; Command Line.
  - *Architectural use:* Makes it easy to draw architectural details or windows directly on a sloped building facade.

**`Camera`** — Displays or hides the camera cone widget in viewport.
  - *Where:* Viewport
  - *Architectural use:* Sets an accurate human-eye perspective viewpoint for design visualization.

**`CheckNewObjects`** — Enables automatic validation of new objects for invalid geometry.
  - *Key note:* Can slow imports and complex modeling.
  - *Where:* Command Line (toggle).
  - *Architectural use:* Keeps the architectural model valid for BIM or fabrication processes.

**`CommandList`** — Opens window listing all available Rhino commands.
  - *Where:* Command Line.
  - *Architectural use:* Quick reference for architects to explore the available modeling tools.

**`Containers`** — Manages panel and toolbar arrangements for workspace organization.
  - *Where:* UI.
  - *Architectural use:* Groups tools for massing and documentation separately.

**`FileExplorer`** — Quick access to computer files from within Rhino.
  - *Where:* UI Panel.
  - *Architectural use:* Drag-and-drop furniture component models into the project.

**`FullScreen`** — Fills monitor with viewport, hiding UI elements.
  - *Key note:* Press ESC to return.
  - *Where:* UI
  - *Architectural use:* Immersive architectural design presentation to clients without UI distraction.

**`Linetypes`** — Opens panel tab for managing document line type definitions.
  - *Where:* UI Panel.
  - *Architectural use:* Sets the dashed line style for structural elements below the floor in plans.

**`Menus`** — Opens editor window for customizing Rhino menus.
  - *Where:* Editor Window.
  - *Architectural use:* Builds a custom menu containing only lighting and structural analysis tools.

**`OptionsExport / OptionsImport`** — Exports or imports Rhino options settings to/from file.
  - *Where:* Command Line.
  - *Architectural use:* Shares command alias standards or work profiles among members of an architecture office team.

**`Reset`** — Returns window layout and settings to defaults.
  - *Where:* Command Line.
  - *Architectural use:* Restores a messy workspace after using a third-party plugin.

**`SaveACopy`** — Saves a copy of the model without replacing the current file.
  - *Where:* Menu File
  - *Architectural use:* Saves a backup version (milestone) of the project before a major operation on the building mass.

**`SaveWindowLayout`** — Saves customized workspace layout arrangement.
  - *Where:* Command Line
  - *Architectural use:* Saves a dual-screen layout optimized for Grasshopper and the Rhino viewport.

---

## Geometry Creation

**`3DFace`** — Creates standalone mesh or SubD face, can be added to existing objects.
  - *Where:* Toolbar: Mesh Creation, STL Tools, SubD Tools; Menu: Mesh > Append Face.
  - *Architectural use:* Creating custom architectural surfaces or patching mesh/SubD models.

**`Arc`** — Draws arc with center, start point, angle, and direction options.
  - *Where:* Toolbar: Curve Drawing; Menu: Curve > Arc.
  - *Architectural use:* Creates curved elements in plans or structural details.

**`Cap`** — Closes flat holes on surfaces or polysurfaces to make solid objects.
  - *Key note:* Only works on truly planar holes.
  - *Where:* Command Line
  - *Architectural use:* Caps the top of extruded columns or walls so they become closed volumes.

**`DivideAlongCreases`** — Divides surface at creases to fix boolean operations.
  - *Key note:* Recommended when booleans fail on internal tangent surfaces.
  - *Where:* Command Line.
  - *Architectural use:* Repairs complex geometry before performing volume cuts.

**`PushPull`** — Dynamically adds or subtracts volume by pulling surface faces.
  - *Key note:* More intuitive than traditional Booleans for volume editing.
  - *Where:* Command Line
  - *Architectural use:* Interactive massing of buildings for volume and void studies.

**`ShrinkWrap`** — Creates watertight mesh wrapping a set of selected geometry.
  - *Key note:* Highly effective for fixing leaking models or 3D scan data.
  - *Requires:* NURBS, SubD, Mesh, Point clouds.
  - *Where:* Toolbar: Mesh Tools; Menu: Mesh > ShrinkWrap; API.
  - *Architectural use:* Joins various architectural components into one solid mass for a 3D-printed maquette.

---

## Editing & Transforms

**`Boolean2Objects`** — Interactively explores boolean operation possibilities between two objects.
  - *Key note:* Currently only works with exactly two objects.
  - *Where:* Command Line.
  - *Architectural use:* Quickly explores mass relationships between building elements before fixing the final form.

**`BooleanDifference`** — Subtracts one set of solid objects from another.
  - *Key note:* Often fails on non-manifold geometry; PushPull is a stronger alternative in Rhino 8.
  - *Where:* Command Line
  - *Architectural use:* Creates window or door openings in a solid building mass.

**`BooleanSplit`** — Splits base object using a cutter, keeping all parts.
  - *Key note:* Safer alternative to BooleanDifference — allows manual part selection.
  - *Where:* Command Line.
  - *Architectural use:* Divides the building mass into different zones without losing the original volume.

**`Curve(s) 2 Robot`** — Prepares Rhino curves for robot simulation.
  - *Requires:* RoboDK software installed.
  - *Where:* Grasshopper Component (RoboDK).
  - *Architectural use:* Converts design paths into robot arm movements for digital fabrication of architectural components.

**`CurveBoolean`** — Cuts, splits, and combines overlapping curves by region.
  - *Key note:* Very effective for cleaning imported CAD floor plans.
  - *Where:* Command Line
  - *Architectural use:* Calculates the net floor area by combining complex wall lines.

**`FilletSrfCrv`** — Creates a fillet between a surface and a curve.
  - *Where:* Command Line.
  - *Architectural use:* Models the junction between a round column and a sloped roof plane.

**`FilletSrfToRail`** — Creates fillet surface following a specific rail curve.
  - *Where:* Command Line.
  - *Architectural use:* Creates molding or profile trim details at the corners of a curved building wall.

**`FitCurveToSurface`** — Moves curve parametrization onto a surface.
  - *Where:* Command Line.
  - *Architectural use:* Adjusts facade line patterns to follow the contour of an organic building surface.

**`GumballDynamicRelocate`** — Moves Gumball widget without exiting the active command.
  - *Where:* Rhino UI.
  - *Architectural use:* Sets a custom rotation point on a design element while adjusting its form.

**`Intersect`** — Computes intersection between two or more objects.
  - *Key note:* First step in many boolean operations.
  - *Where:* UI Menu
  - *Architectural use:* Finds the intersection line between two touching building masses.

**`Unroll / UnrollSrf`** — Flattens a developable BRep/Surface into a 2D pattern.
  - *Key note:* Use `_UnjoinEdge` to control where the surface splits.
  - *Where:* Grasshopper Component (FabTools); Command Line.
  - *Architectural use:* Creating laser or CNC cutting patterns (templates) for singly curved facade components.

---

## Selection

**`SelBadObjects`** — Selects objects in the document identified as invalid.
  - *Key note:* Selected objects must be repaired for geometry operations to succeed.
  - *Where:* Command Line.
  - *Architectural use:* Cleans up the model from messy geometry imported from other software.

**`SelFacesToBoundary`** — Selects SubD or mesh faces within a specified boundary.
  - *Where:* Command Line.
  - *Architectural use:* Selects a set of mesh facade panels in a given area to change their material.

**`SelShortCrv`** — Selects curves shorter than a specified length.
  - *Key note:* Very useful for cleaning "dirty" imported curves.
  - *Where:* Command Line.
  - *Architectural use:* Cleans up microscopic details in an imported AutoCAD plan that cause Boolean failures.

**`SelSmall`** — Selects objects smaller than a specified bounding box size.
  - *Key note:* May not find objects that are long but very thin.
  - *Where:* Command Line.
  - *Architectural use:* Removes small modeling artifacts created accidentally during design.

---

## Clipping & Sections

**`ClippingDrawings`** — Generates dynamic 2D vector output from clipping planes that auto-updates.
  - *Key note:* Live-linked to 3D model, unlike static Make2D.
  - *Where:* Rhino UI
  - *Architectural use:* Producing architectural plan and section drawings that always stay in sync with the latest model.

**`ClippingSections`** — Manages and creates section views using clipping planes with additional properties.
  - *Key note:* Supports Selective Clipping to cut specific objects only.
  - *Where:* Command Line
  - *Architectural use:* Views the relationships between interior spaces in the building model dynamically.

**`Create Drawings`** — Extracts dynamic 2D vector drawings from clipping planes.
  - *Key note:* Drawings update dynamically with model changes.
  - *Where:* Menu Drafting > Sections or Command Line.
  - *Architectural use:* Producing 2D construction documents (plans and sections) directly from the 3D model.

**`Edit Drawings / EditClippingDrawings`** — Modifies settings of previously created section/2D drawings.
  - *Key note:* Allows adding hidden lines or adjusting hatching.
  - *Where:* Menu Drafting > Sections or Command Line.
  - *Architectural use:* Adjusts the aesthetic appearance of elevation or plan drawings.

**`ExportClippingDrawings`** — Exports section drawings to various external file formats.
  - *Where:* Command Line
  - *Architectural use:* Sends building section drawings to other CAD applications to finish the working drawings.

**`ExportClippingSectionInfo`** — Exports section data information to CSV file format.
  - *Key note:* Can be used for data analysis or project management integration.
  - *Where:* Command Line.
  - *Architectural use:* Extracts section area data or coordinates for material volume calculations.

**`Update Clipping Drawings`** — Manually updates section drawings to include latest model changes.
  - *Where:* Command Line.
  - *Architectural use:* Ensures plan documents reflect the latest changes to construction details.

---

## Analysis

**`CrvStart`** — Places a point at the start of a curve.
  - *Key note:* Used to find gaps on curves that should be closed.
  - *Where:* Command Line.
  - *Architectural use:* Diagnoses floor or wall profile curves that fail to join because they are not tight.

**`Dir`** — Displays and edits surface normal direction or curve direction.
  - *Key note:* Crucial for boolean success on open objects.
  - *Where:* Command Line.
  - *Architectural use:* Ensures exterior wall normals face the correct direction for energy calculations.

**`Check`** — Validates geometry for errors.
  - *Where:* Command Line.
  - *Architectural use:* Ensures model integrity before Boolean operations or export.

**`CurvatureAnalysis`** — Displays surface curvature analysis.
  - *Architectural use:* Determines the fabrication feasibility of curved facade panels.

**`Zebra`** — Surface continuity analysis with stripe visualization.
  - *Architectural use:* Checks the quality of the joints between surfaces.

**`ShowEdges`** — Highlights naked and non-manifold edges.
  - *Architectural use:* Finds gaps in an open BRep before Boolean operations.

**`DraftAngleAnalysis`** — Draft angle visualization for fabrication.
  - *Architectural use:* Checks draft angles on molds or prefabricated panels.

---

## Mesh & SubD

**`Inset`** — Creates face-based edge offsetting.
  - *Key note:* Common preparation before PushPull.
  - *Where:* Command Line
  - *Architectural use:* Creates window frames on a wall surface before extruding.

**`QuadRemesh`** — Creates quad-based mesh from various input geometry.
  - *Key note:* Ideal for rendering, animation, and reverse engineering.
  - *Where:* Command Line
  - *Architectural use:* Converts a 3D-scanned model into clean geometry for structural analysis.

**`SubDCrease`** — Adds smooth or sharp creases to Subdivision surfaces.
  - *Key note:* Allows fillet-like features without adding vertex complexity.
  - *Where:* Command Line
  - *Architectural use:* Defines crisp edge details on an organic roof model made with SubD.

---

## Block Management

**`AddObjectsToBlock`** — Adds selected objects to an existing embedded block definition.
  - *Where:* Toolbar: Block; Menu: Edit > Blocks > Add Objects to Block; Command Line.
  - *Architectural use:* Groups new elements into an existing building component block definition.

**`CreateUniqueBlock`** — Copies a block instance and assigns it a new unique block definition.
  - *Where:* Command Line.
  - *Architectural use:* Turns one facade module type into a unique variant without affecting the other standard modules.

---

## Scripting & Dev Tools

**`MacroEditor / Macros`** — Opens dialog window for creating, editing, and managing command macros.
  - *Key note:* Useful for testing command sequences before assigning to toolbar.
  - *Where:* Menu Tools > Commands > Macro Editor.
  - *Architectural use:* Automates repetitive workflows such as setting up the standard layers of an architectural project.

**`ReadCommandFile`** — Runs command macros from an external text file.
  - *Key note:* File is interpreted as if typed in command line.
  - *Where:* Menu Tools > Commands > Read from File.
  - *Architectural use:* Imports site survey coordinate data from a text file to create site curves.

**`rhinocode`** — CLI utility for managing Rhino scripting infrastructure.
  - *Key note:* Requires StartScriptServer to run inside Rhino.
  - *Where:* External Terminal (OS Command Line).
  - *Architectural use:* Automates the build process of custom plugins for generative architecture workflows.

**`ScriptEditor`** — Unified code editor supporting CPython 3 and .NET (C#) in Rhino and Grasshopper.
  - *Key note:* Supports advanced debugging (breakpoints, SDK Mode).
  - *Where:* Rhino UI
  - *Architectural use:* Developing custom tools for complex geometry optimization or material data management.

**`StartScriptServer`** — Starts internal script server for external utility communication.
  - *Key note:* Prerequisite for `rhinocode` CLI to function.
  - *Where:* Rhino Command Line.
  - *Architectural use:* Environment preparation for external integration between Rhino and other analysis tools.

---

## RhinoCommon API — Document

**`Add`** — Adds base geometry to the document object table.
  - *Key note:* Base geometry must not be null.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Stores building geometry such as walls or columns permanently in the Rhino document.

**`Add (Layer)`** — Adds a new layer to the document layer table.
  - *Requires:* Layer name (String), Layer color (Color) optional.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Automates creation of the layer structure for building elements such as walls, windows, and floors.

**`AddBrep`** — Adds a Brep geometry to the Rhino document.
  - *Key note:* Can include options to split surfaces with kinks.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Brings algorithm-generated building masses into the Rhino model for documentation.

**`AddLayer`** — Adds a new layer to the document layer table.
  - *Key note:* Current layer references may become invalid after this call.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Sets up object management by discipline (e.g. Structure, MEP) automatically through scripts.

**`AddPath`** — Adds a series of layers based on a specified path string.
  - *Key note:* Uses standard component name separator (::).
  - *Requires:* Layer path (String, e.g., "Dinding::Lantai1"), Color (optional).
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Automatically creates an organized architectural layer hierarchy (Building > Floor > Component).

**`AddSphere`** — Adds a sphere object to the Rhino document.
  - *Where:* Scripting (GhPython).
  - *Architectural use:* Creates primitive geometry for spatial analysis or decorative elements.

**`Show`** — Restores hidden objects to visible mode.
  - *Requires:* ObjRef/RhinoObject/Guid objectId, Boolean ignoreLayerMode.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Shows again building elements that were hidden earlier, for presentation.

**`Transform`** — Applies a transformation to an existing object.
  - *Key note:* Object cannot be transformed if on a locked layer.
  - *Requires:* ObjRef/RhinoObject/Guid objectId, Transform xform, Boolean deleteOriginal.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Moves, rotates, or scales building masses based on a transformation matrix.

---

## RhinoCommon API — Geometry

**`Brep.CapPlanarHoles`** — Closes all planar holes on a Brep to create a solid object.
  - *Requires:* Double tolerance.
  - *Where:* RhinoCommon API
  - *Architectural use:* Ensures the building mass model is 'water-tight' (solid) before volume analysis.

**`Brep.CreateBooleanDifference`** — Computes solid difference (Boolean Difference) between Brep sets.
  - *Key note:* Highly dependent on surface orientation (normals); may fail on coplanar surfaces.
  - *Requires:* IEnumerable firstSet, IEnumerable secondSet, Double tolerance.
  - *Where:* RhinoCommon API
  - *Architectural use:* Creates window openings or voids in a building wall mass.

**`Brep.CreateBooleanUnion`** — Joins multiple Brep objects into a single solid union.
  - *Key note:* Requires physically overlapping objects to succeed.
  - *Requires:* IEnumerable breps, Double tolerance.
  - *Where:* RhinoCommon API
  - *Architectural use:* Merges various touching structural elements into a single geometry.

**`Brep.CreateContourCurves`** — Creates contour curves by slicing a Brep with a plane or interval.
  - *Requires:* Brep brepToContour, Plane sectionPlane or Point3d start/end with interval.
  - *Where:* RhinoCommon API
  - *Architectural use:* Creates site ground contour lines or plan lines at a given height from the 3D model.

**`BrepEdge.AdjacentFaces()`** — Gets indices of all BrepFaces using this edge.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Analyzes the topology of the building mass, for example finding walls that meet at one corner.

**`Brep x Plane`** — Performs intersection between a Brep and an infinite plane.
  - *Key note:* Very useful for creating sections.
  - *Requires:* Brep brep, Plane plane, Double tolerance.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Creates plan or section drawings of the building from a 3D Brep model.

**`Mesh.CreateContourCurves`** — Creates contour curves on a mesh based on section plane or linear axis.
  - *Requires:* Mesh meshToContour, Plane sectionPlane
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Creates topographic contour lines from site mesh data.

**`Mesh.CreateFromCurvePipe`** — Creates a pipe-shaped mesh around a curve.
  - *Requires:* Curve curve, Double radius, Int32 segments, Int32 accuracy, MeshPipeCapStyle capType, Boolean faceted.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Models structural pipe-frame elements or railings.

**`Curve.ClosestPoint(Point3d, out Double)`** — Finds the closest parameter on a curve from a given test point.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Computes the nearest location of building elements to a given curve path.

**`Curve.DivideByCount`** — Divides a curve into a specified number of equal segments.
  - *Requires:* Int32 count, Boolean includeEnds.
  - *Where:* RhinoCommon API
  - *Architectural use:* Determines placement points for columns or facade panels along a perimeter line.

**`Surface.Domain`** — Gets the parametric domain range of a surface in a specified direction.
  - *Key note:* Essential for UV coordinate normalization.
  - *Requires:* Int32 direction (0=U, 1=V).
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Determines boundaries for dividing facade panels on a curved surface.

**`Brep.JoinBreps`** — Joins multiple Breps into one.
  - *Key note:* May produce invalid geometry if outside tolerance.
  - *Requires:* IEnumerable breps, Double tolerance.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Joins surface panels into a single building shell.

**`Mesh.CreateFromBrep`** — Creates mesh representation from a Brep or NURBS surface.
  - *Key note:* Mesh quality determined by meshing parameters.
  - *Requires:* Brep brep, MeshingParameters settings.
  - *Where:* RhinoCommon API
  - *Architectural use:* Converts a building mass model into a mesh for real-time visualization or structural analysis.

**`Surface.PointAt`** — Evaluates a surface at specific U, V parameters to get a 3D point.
  - *Requires:* Double u, Double v.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Places structural components precisely on a parametric roof surface.

**`Surface.Split`** — Divides a surface into two parts at a specified parameter.
  - *Key note:* Parameter must be within the domain interval.
  - *Requires:* Int32 direction (0=V, 1=H), Double parameter.
  - *Where:* Scripting (RhinoCommon API).
  - *Architectural use:* Divides a floor or wall plane into several construction parts.

**`SubD.CreateFromMesh`** — Creates SubD from a mesh input.
  - *Where:* RhinoCommon API
  - *Architectural use:* Converts a 3D scan mesh into a smooth surface for organic modeling.

**`SubD.ToBrep`** — Converts SubD to BRep representation.
  - *Where:* RhinoCommon API
  - *Architectural use:* Prepares SubD geometry for Boolean operations or fabrication export.

---

## Grasshopper Operations

**`AddObject`** — Adds a new object to the Grasshopper document.
  - *Key note:* No action if object already exists.
  - *Requires:* IGH_DocumentObject docObject, Boolean update, Int32 index (optional).
  - *Where:* Scripting
  - *Architectural use:* Automatically creates new parametric nodes for generative design workflows.

**`AddSource`** — Connects a new source parameter to an input parameter.
  - *Key note:* Calling during active solution may cause 'object Expired' error.
  - *Requires:* IGH_Param source.
  - *Where:* Scripting (C#
  - *Architectural use:* Dynamically connects design logic based on user input.

**`Bake Objects To File`** — Inserts objects into an external Rhino file with attributes.
  - *Requires:* Geometry, Rhino attributes, user attributes, file path.
  - *Where:* Grasshopper Component (Elefront).
  - *Architectural use:* Automatically exports 3D model elements to separate files for managing large projects.

**`C# Script Component`** — Component for writing custom C# code within Grasshopper.
  - *Key note:* Supports debugging and full RhinoCommon API access.
  - *Where:* Grasshopper Canvas (Maths > Script).
  - *Architectural use:* Builds complex, custom generative architectural modeling algorithms.

**`ExpireSolution`** — Marks the current solution as invalid and triggers recomputation.
  - *Key note:* Used in script loops or real-time external data.
  - *Where:* Scripting (C#
  - *Architectural use:* Automatically updates energy or structural simulations when parameters change.

**`Flatten`** — Removes all branch hierarchy in a data tree, converting to a single list.
  - *Where:* Grasshopper Component
  - *Architectural use:* Merges all panels from various floors into a single list for overall numbering.

**`Flip Matrix`** — Swaps rows and columns in a matrix-structured data tree.
  - *Key note:* Works best on uniform (grid) data structures.
  - *Where:* Grasshopper Component.
  - *Architectural use:* Changes the orientation of the frame structure selection from horizontal to vertical on a grid facade.

**`Graft`** — Creates an independent branch for each data element in a tree.
  - *Key note:* Each item becomes a 'leaf' in its own branch.
  - *Where:* Grasshopper Component
  - *Architectural use:* Ensures each column point is processed individually when matching height parameters.

**`Longest List`** — Configures data matching by repeating elements of shorter lists to match the longest.
  - *Key note:* Options: Repeat First, Repeat Last (default), Interpolate, Wrap, Flip.
  - *Where:* Grasshopper Component.
  - *Architectural use:* Connects a set of base points to a single apex point of a tent structure.

**`Param Viewer`** — Tool for visualizing data tree hierarchy structure.
  - *Key note:* Shows branch count and element count (N) per branch.
  - *Where:* Grasshopper UI.
  - *Architectural use:* Checks whether the facade panel data is correctly split by floor.

**`Path Mapper`** — Performs tree path remapping using lexical masks.
  - *Key note:* Very powerful but risky if mapping is incorrect.
  - *Where:* Grasshopper Component.
  - *Architectural use:* Groups grid points in a custom way for complex structural frame patterns.

**`Python 3 Script Component`** — Grasshopper component for running Python 3 scripts.
  - *Key note:* Uses CPython; supports PyPI and NuGet packages.
  - *Where:* Grasshopper Canvas (Maths > Script).
  - *Architectural use:* Automates environmental data analysis or parametric geometry creation using Python.

**`ScheduleSolution`** — Schedules a new Grasshopper solution after a specified delay.
  - *Key note:* Thread-safe, suitable for external data updates.
  - *Where:* Scripting (Grasshopper API).
  - *Architectural use:* Runs evolutionary optimization step by step without freezing the interface.

**`Shortest List`** — Configures data matching by trimming longer lists to match the shortest.
  - *Key note:* Options: Trim End, Trim Start, Interpolate.
  - *Where:* Grasshopper Component.
  - *Architectural use:* Balances the number of materials with the number of modules when one data set has surplus elements.

**`Split Tree`** — Divides a data tree into two parts based on a string mask.
  - *Key note:* Preserves original tree structure in unselected part with null values.
  - *Where:* Grasshopper Component.
  - *Architectural use:* Separates the glass panels on the north side of the building to assign a different material.

---

## Third-Party (Kangaroo / Weaverbird / Others)

**`Anchor`** — Locks point positions to their original location during physics simulation.
  - *Requires:* Points, Strength.
  - *Where:* Grasshopper Component (Kangaroo 2).
  - *Architectural use:* Defines static support points on a cable or membrane roof structure.

**`AssembleModel`** — Assembles a structural model from various component entities.
  - *Key note:* Used before running structural analysis.
  - *Where:* Grasshopper Component (Alpaca4d).
  - *Architectural use:* Building a digital structural analysis model from architectural elements for engineering simulation.

**`AssignPIndex`** — Assigns particle indices to goals based on point positions.
  - *Key note:* If ByCurrent is true, comparison uses current positions, not initial.
  - *Requires:* Goal object, Tolerance (Double), ByCurrent (Boolean).
  - *Where:* Scripting (C#
  - *Architectural use:* Dynamically connects structural elements during the form-finding process.

**`CoPlanar`** — Pulls a set of points toward the best-fit plane.
  - *Where:* Grasshopper Component (Kangaroo 2).
  - *Architectural use:* Rationalization of hexagonal facade panels so they can be produced from flat sheet material.

**`Length`** — Attempts to maintain the distance between two points at a specified value.
  - *Key note:* High strength minimizes length change.
  - *Requires:* Lines/Endpoints, Target distance, Strength.
  - *Where:* Grasshopper Component (Kangaroo 2).
  - *Architectural use:* Simulates a cable-membrane structure where the cable length is optimized for a given tension.

**`Mesh From Lines (Weaverbird)`** — Creates mesh from a network of intersecting lines.
  - *Key note:* Often used for grid-shell structures.
  - *Where:* Grasshopper Component (Weaverbird).
  - *Architectural use:* Creating complex mesh surfaces from a linear structural frame in parametric design.

---

## Other / Specialised

**`BakeMapping`** — Moves texture from one mesh UV to another to create a new texture map.
  - *Where:* Command Line.
  - *Architectural use:* Combines several facade materials into a single texture atlas to optimize real-time visualization.

**`Building Mass (Boundary and Area)`** — Creates building mass based on boundary shape constrained by total floor area.
  - *Key note:* Very useful for early-stage feasibility studies.
  - *Where:* Grasshopper Component (LunchBox).
  - *Architectural use:* Automatic building massing based on land-area regulations.

**`Convert Land XML`** — Converts LandXML file to an isolated IFC database.
  - *Where:* Grasshopper Component (GeomGym IFC).
  - *Architectural use:* Integrates topography and infrastructure data into the building information modeling (BIM) workflow.

**`Deconstruct Building`** — Deconstructs a building object into its component parts.
  - *Where:* Grasshopper Component (VisualARQ).
  - *Architectural use:* Audits architectural model data to get specific information per floor.

**`Objects By Layer Name`** — Gets list of object GUIDs based on layer name.
  - *Key note:* Recompute needed if layers change in Rhino.
  - *Where:* Grasshopper Component (BullAnt).
  - *Architectural use:* Manages large model data by selecting elements through the layer organization system.

**`Safe Plane`** — Toolpath utility for robotic fabrication safety.
  - *Key note:* Adds extra LIN movements for robot fabrication safety.
  - *Where:* Grasshopper Component (Robot toolpath).
  - *Architectural use:* Origin point of linear motion projected onto a safe plane for robotic fabrication.
