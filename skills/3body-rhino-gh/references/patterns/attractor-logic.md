# Attractor Logic Pattern

## Intent

**Design goal:** Control size, orientation, or density of elements based on proximity to
attractor points, curves, or surfaces. Close = one extreme; far = the other.

**Architectural uses:**
- Facade openings growing toward a focal point
- Panel depth increasing toward building corners
- Column spacing tightening near entrances
- Texture density radiating from a sculptural feature

---

## Core Mathematics

```
distance > normalized t (0=closest, 1=farthest) > remapped value
```

Key choices:
1. **Falloff**: linear (uniform), squared (fast near), sqrt (fast far)
2. **Multiple attractors**: min distance across all, or sum of influences
3. **Domain**: remap t to [min_val, max_val]

---

## Grasshopper Approach (Built-in Components)

```
[Attractor Point] > [Distance] < [Grid Points]
                         |
                    distances > [Bounds] > [Remap Numbers]
                                             |
                                      [min slider] > target domain
                                      [max slider] >
                                             |
                                      remapped values > use as scale, size, etc.
```

Components:
- `Distance` (Vector tab) > point-to-point distance
- `Bounds` (Maths > Domain) > min/max of list as domain
- `Remap Numbers` (Maths > Util) > maps from source to target domain

---

## GHPython: Single Attractor Point

```
Where to run: GHPython component
Inputs: pts (Point3d, List), attractor (Point3d, Item),
        min_val (Number, Item), max_val (Number, Item),
        falloff (Number, Item: 1=linear, 2=quadratic, 0.5=sqrt)
Outputs: values (Number list)
```

```python
import Rhino.Geometry as rg
import math

if pts is None or attractor is None:
    values = None
else:
    mn = float(min_val) if min_val is not None else 0.0
    mx = float(max_val) if max_val is not None else 1.0
    fo = float(falloff) if falloff is not None else 1.0

    distances = [pt.DistanceTo(attractor) for pt in pts]
    max_dist = max(distances) if distances else 1.0
    min_dist = min(distances) if distances else 0.0
    dist_range = max_dist - min_dist if max_dist != min_dist else 1.0

    values = []
    for d in distances:
        t = (d - min_dist) / dist_range  # 0 = closest, 1 = farthest
        t = math.pow(t, fo)  # apply falloff curve
        v = mx - t * (mx - mn)  # invert: close = big
        values.append(v)
```

---

## GHPython: Multiple Attractor Points

```
Where to run: GHPython component
Inputs: pts (Point3d, List), attractors (Point3d, List),
        min_val (Number, Item), max_val (Number, Item)
Outputs: values (Number list)
```

```python
import Rhino.Geometry as rg

if pts is None or attractors is None or len(attractors) == 0:
    values = None
else:
    mn = float(min_val) if min_val is not None else 0.0
    mx = float(max_val) if max_val is not None else 1.0

    # Use minimum distance to any attractor
    min_distances = []
    for pt in pts:
        d = min(pt.DistanceTo(a) for a in attractors)
        min_distances.append(d)

    max_d = max(min_distances) if min_distances else 1.0
    min_d = min(min_distances) if min_distances else 0.0
    d_range = max_d - min_d if max_d != min_d else 1.0

    values = []
    for d in min_distances:
        t = (d - min_d) / d_range
        v = mx - t * (mx - mn)
        values.append(v)
```

---

## GHPython: Attractor Curve

```
Where to run: GHPython component
Inputs: pts (Point3d, List), attractor_crv (Curve, Item),
        min_val (Number, Item), max_val (Number, Item)
Outputs: values (Number list), closest_pts (Point3d list)
```

```python
import Rhino.Geometry as rg

if pts is None or attractor_crv is None:
    values = closest_pts = None
else:
    mn = float(min_val) if min_val is not None else 0.0
    mx = float(max_val) if max_val is not None else 1.0

    distances = []
    closest_pts = []
    for pt in pts:
        success, t = attractor_crv.ClosestPoint(pt)
        if success:
            cp = attractor_crv.PointAt(t)
            closest_pts.append(cp)
            distances.append(pt.DistanceTo(cp))
        else:
            closest_pts.append(pt)
            distances.append(0.0)

    max_d = max(distances) if distances else 1.0
    min_d = min(distances) if distances else 0.0
    d_range = max_d - min_d if max_d != min_d else 1.0

    values = []
    for d in distances:
        t = (d - min_d) / d_range
        v = mx - t * (mx - mn)
        values.append(v)
```

---

## Combining Attractor with Panelization

Common workflow: use attractor values to scale panel openings.

```
[Surface] > [UV Grid] > panel centers
                              |
                              v
[Attractor Point] > [Distance] > [Remap] > opening_ratios
                                                 |
                                                 v
                                    [Scale panels by ratio]
```

In GHPython, apply attractor values to panel geometry:
```python
# inputs: panels (Brep, List), values (Number, List)
# outputs: scaled_panels

import Rhino.Geometry as rg

if panels is None or values is None:
    scaled_panels = None
else:
    scaled_panels = []
    for panel, val in zip(panels, values):
        if panel is None:
            scaled_panels.append(None)
            continue
        mp = rg.AreaMassProperties.Compute(panel)
        if mp is None:
            scaled_panels.append(panel)
            continue
        center = mp.Centroid
        scale = rg.Transform.Scale(center, val)
        dup = panel.DuplicateBrep()
        dup.Transform(scale)
        scaled_panels.append(dup)
```
