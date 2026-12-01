# Structural Grid Pattern

## Intent

**Design goal:** Generate spatial structural frameworks — regular grids, diagrids, space frames,
or column-beam systems — that align with a surface or set of bounding curves.

**Architectural uses:**
- Column grids aligned to a floor plate curve
- Diagrid facade structure on a freeform surface
- Space frame for a roof canopy
- Structural mullion layout for curtain walls

---

## Grasshopper Approach: Regular Column Grid

```
[Rectangle] > [Divide Surface] > Grid Points
                                      |
                                      v
                              [Line SDL] (vertical columns)
                              [Pipe] (optional: round columns)
```

Components:
- `Divide Surface` (Surface tab) > produces UV grid points
- `Line SDL` (Curve > Primitive) > start point, direction, length
- `Pipe` (Surface tab) > turns lines into round columns

---

## GHPython: Column Grid from Boundary Curve

```
Where to run: GHPython component
Inputs: boundary (Curve, Item), grid_x (Number, Item), grid_y (Number, Item),
        height (Number, Item), radius (Number, Item)
Outputs: columns (Brep list), base_pts (Point3d list)
```

```python
import Rhino.Geometry as rg

if boundary is None or grid_x is None or grid_y is None:
    columns = base_pts = None
else:
    bbox = boundary.GetBoundingBox(True)
    x_min, y_min = bbox.Min.X, bbox.Min.Y
    x_max, y_max = bbox.Max.X, bbox.Max.Y

    gx = max(1, int(grid_x))
    gy = max(1, int(grid_y))
    h = float(height) if height else 3.0
    r = float(radius) if radius else 0.15

    columns = []
    base_pts = []

    for i in range(gx + 1):
        x = x_min + (x_max - x_min) * i / gx
        for j in range(gy + 1):
            y = y_min + (y_max - y_min) * j / gy
            pt = rg.Point3d(x, y, 0)

            # Check if point is inside boundary curve
            result = boundary.Contains(pt, rg.Plane.WorldXY, 0.001)
            if result == rg.PointContainment.Inside:
                base_pts.append(pt)
                # Create column as cylinder
                circle = rg.Circle(rg.Plane(pt, rg.Vector3d.ZAxis), r)
                cyl = rg.Cylinder(circle, h)
                brep = cyl.ToBrep(True, True)  # cap top and bottom
                if brep and brep.IsValid:
                    columns.append(brep)
```

---

## GHPython: Diagrid from Surface

```
Where to run: GHPython component
Inputs: srf (Surface or Brep, Item), u_count (Integer, Item), v_count (Integer, Item)
Outputs: diag_lines (Line list), nodes (Point3d list)
```

```python
import Rhino.Geometry as rg

if srf is None:
    diag_lines = nodes = None
else:
    if isinstance(srf, rg.Brep):
        surface = srf.Faces[0].UnderlyingSurface()
    elif isinstance(srf, rg.Surface):
        surface = srf
    else:
        diag_lines = nodes = None
        raise Exception(f"Expected Surface or Brep, got {type(srf).__name__}")

    u_dom = surface.Domain(0)
    v_dom = surface.Domain(1)
    u_n = max(2, int(u_count))
    v_n = max(2, int(v_count))

    # Build point grid
    grid = []
    nodes = []
    for i in range(u_n + 1):
        row = []
        u = u_dom.ParameterAt(i / u_n)
        for j in range(v_n + 1):
            v = v_dom.ParameterAt(j / v_n)
            pt = surface.PointAt(u, v)
            row.append(pt)
            nodes.append(pt)
        grid.append(row)

    # Generate diagonal lines (diagrid pattern)
    diag_lines = []
    for i in range(u_n):
        for j in range(v_n):
            # Diagonal A: (i,j) to (i+1,j+1)
            diag_lines.append(rg.Line(grid[i][j], grid[i+1][j+1]))
            # Diagonal B: (i+1,j) to (i,j+1)
            diag_lines.append(rg.Line(grid[i+1][j], grid[i][j+1]))
```

---

## GHPython: Space Frame from Surface

```
Where to run: GHPython component
Inputs: srf (Surface, Item), u_div (Integer, Item), v_div (Integer, Item), depth (Number, Item)
Outputs: top_members (Line list), bottom_members (Line list), diagonals (Line list)
```

```python
import Rhino.Geometry as rg

if srf is None:
    top_members = bottom_members = diagonals = None
else:
    if isinstance(srf, rg.Brep):
        surface = srf.Faces[0].UnderlyingSurface()
    else:
        surface = srf

    u_dom = surface.Domain(0)
    v_dom = surface.Domain(1)
    u_n = max(2, int(u_div))
    v_n = max(2, int(v_div))
    d = float(depth) if depth else 1.0

    # Top chord grid (on surface)
    top_grid = []
    for i in range(u_n + 1):
        row = []
        u = u_dom.ParameterAt(i / u_n)
        for j in range(v_n + 1):
            v = v_dom.ParameterAt(j / v_n)
            row.append(surface.PointAt(u, v))
        top_grid.append(row)

    # Bottom chord grid (offset by surface normal * depth)
    bot_grid = []
    for i in range(u_n + 1):
        row = []
        u = u_dom.ParameterAt(i / u_n)
        for j in range(v_n + 1):
            v = v_dom.ParameterAt(j / v_n)
            normal = surface.NormalAt(u, v)
            normal.Unitize()
            row.append(surface.PointAt(u, v) - normal * d)
        bot_grid.append(row)

    # Generate members
    top_members = []
    bottom_members = []
    diagonals = []

    for i in range(u_n + 1):
        for j in range(v_n + 1):
            # Top chord: horizontal connections
            if i < u_n:
                top_members.append(rg.Line(top_grid[i][j], top_grid[i+1][j]))
            if j < v_n:
                top_members.append(rg.Line(top_grid[i][j], top_grid[i][j+1]))
            # Bottom chord
            if i < u_n:
                bottom_members.append(rg.Line(bot_grid[i][j], bot_grid[i+1][j]))
            if j < v_n:
                bottom_members.append(rg.Line(bot_grid[i][j], bot_grid[i][j+1]))
            # Diagonals (vertical web members)
            diagonals.append(rg.Line(top_grid[i][j], bot_grid[i][j]))
```
