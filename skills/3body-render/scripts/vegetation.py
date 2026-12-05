"""Engine-free scene extras (R3): seeded scatter, trees, ground cover and a scale figure as plain meshes.

A mesh is (vertices [(x, y, z)], faces [(i, j, k[, l])]). Backends only add these meshes and set z from the
terrain. Tree types are data (../data/trees.json). Nothing here runs unless the spec's extras ask for it."""
import math
import random


def scatter(area, spacing, keep_out=(), seed=0, tries=30):
    """Poisson-disc points in area [x0, y0, x1, y1], at least `spacing` apart, outside the keep_out boxes."""
    x0, y0, x1, y1 = area
    rng, cell = random.Random(seed), spacing / math.sqrt(2)
    grid, pts, active = {}, [], []

    def free(x, y):
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        if any(a <= x <= c and b <= y <= d for a, b, c, d in keep_out):
            return False
        gx, gy = int((x - x0) / cell), int((y - y0) / cell)
        for i in range(gx - 2, gx + 3):
            for j in range(gy - 2, gy + 3):
                p = grid.get((i, j))
                if p and (p[0] - x) ** 2 + (p[1] - y) ** 2 < spacing ** 2:
                    return False
        return True

    def add(x, y):
        grid[(int((x - x0) / cell), int((y - y0) / cell))] = (x, y)
        pts.append((x, y))
        active.append((x, y))

    for _ in range(200):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if free(x, y):
            add(x, y)
            break
    while active:
        x, y = active.pop(rng.randrange(len(active)))
        for _ in range(tries):
            r, a = rng.uniform(spacing, 2 * spacing), rng.uniform(0, 2 * math.pi)
            nx, ny = x + r * math.cos(a), y + r * math.sin(a)
            if free(nx, ny):
                add(nx, ny)
                active.append((x, y))
                break
    return pts


def _card(verts, faces, c, size, rng):
    """One leaf card: a quad of edge `size` around point c, in a random orientation."""
    a, t = rng.uniform(0, 2 * math.pi), rng.uniform(-1.2, 1.2)
    u = (math.cos(a) * size / 2, math.sin(a) * size / 2, 0)
    v = (-math.sin(a) * math.cos(t) * size / 2, math.cos(a) * math.cos(t) * size / 2, math.sin(t) * size / 2)
    n = len(verts)
    for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        verts.append(tuple(c[k] + su * u[k] + sv * v[k] for k in range(3)))
    faces.append((n, n + 1, n + 2, n + 3))


def tree(t, base, seed=0, sides=7):
    """{'bark': mesh, 'leaf': mesh} for tree type t at base (x, y, z)."""
    rng = random.Random(seed)
    h = rng.uniform(*t["height_m"])
    r = rng.uniform(*t["trunk_radius_m"])
    lean, la = math.radians(rng.uniform(0, t["lean_deg"])), rng.uniform(0, 2 * math.pi)
    axis = lambda z: (base[0] + math.sin(lean) * math.cos(la) * z, base[1] + math.sin(lean) * math.sin(la) * z,
                      base[2] + z)
    bv, bf, rings = [], [], 8
    for i in range(rings + 1):
        z = h * i / rings
        cx, cy, cz = axis(z)
        rr = r * (1 - 0.85 * i / rings)
        bv += [(cx + rr * math.cos(2 * math.pi * k / sides), cy + rr * math.sin(2 * math.pi * k / sides), cz)
               for k in range(sides)]
    for i in range(rings):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            bf.append((a, b, b + sides, a + sides))
    lv, lf = [], []
    crown0 = h * (1 - t["crown_fraction"])
    for _ in range(t["branches"]):
        z = rng.uniform(crown0, h * 0.97)
        length = rng.uniform(*t["branch_length_m"]) * (1.15 - (z - crown0) / (h - crown0 + 1e-9) * 0.6)
        a = rng.uniform(0, 2 * math.pi)
        cx, cy, cz = axis(z)
        tip = (cx + length * math.cos(a), cy + length * math.sin(a), cz + length * 0.25)
        n = len(bv)
        bv += [(cx, cy, cz), (cx, cy, cz + r * 0.3), tip]
        bf.append((n, n + 1, n + 2))
        for _ in range(t["cards_per_branch"]):
            f = rng.uniform(0.35, 1.0)
            c = (cx + f * (tip[0] - cx) + rng.gauss(0, 0.5), cy + f * (tip[1] - cy) + rng.gauss(0, 0.5),
                 cz + f * (tip[2] - cz) + rng.gauss(0, 0.35))
            _card(lv, lf, (c[0], c[1], min(c[2], base[2] + h)), t["leaf_size_m"] * rng.uniform(0.7, 1.2), rng)
    return {"bark": (bv, bf), "leaf": (lv, lf)}


BLADES = 9  # blades in one ground-cover tuft; faces come in groups of BLADES, one group per tuft


def ground_cover(area, per_m2, seed=0, height=(0.12, 0.45)):
    """Grass and fern tufts of thin leaning blades on z = 0; the backend drops each tuft to the terrain."""
    rng = random.Random(seed)
    x0, y0, x1, y1 = area
    verts, faces = [], []
    for _ in range(int((x1 - x0) * (y1 - y0) * per_m2)):
        x, y, hh = rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(*height)
        for _ in range(BLADES):
            a, w = rng.uniform(0, 2 * math.pi), rng.uniform(0.008, 0.022)  # thin grass, not broad leaves
            lean, h = rng.uniform(0.1, 0.6) * hh, hh * rng.uniform(0.6, 1.0)  # h <= hh <= height[1]
            n = len(verts)
            verts += [(x - w * math.sin(a), y + w * math.cos(a), 0), (x + w * math.sin(a), y - w * math.cos(a), 0),
                      (x + lean * math.cos(a), y + lean * math.sin(a), h)]
            faces.append((n, n + 1, n + 2))
    return verts, faces


def person(base, height=1.72, sides=8):
    """A plain standing figure for scale: body cylinder and head, no detail (entourage only on request)."""
    x, y, z = base
    verts, faces = [], []
    for z0, z1, r0, r1 in ((0, height * 0.82, 0.17, 0.2), (height * 0.84, height, 0.1, 0.07)):
        n = len(verts)
        for zz, rr in ((z0, r0), (z1, r1)):
            verts += [(x + rr * math.cos(2 * math.pi * k / sides), y + rr * math.sin(2 * math.pi * k / sides),
                       z + zz) for k in range(sides)]
        faces += [(n + k, n + (k + 1) % sides, n + sides + (k + 1) % sides, n + sides + k) for k in range(sides)]
    return verts, faces


def _resample(points, step):
    """Points along the polyline about `step` m apart, so the strip follows a coarse terrain mesh."""
    out = [tuple(points[0])]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        n = max(1, round(math.hypot(x1 - x0, y1 - y0) / step))
        out += [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(1, n + 1)]
    return out


def path_strip(points, width, drop, step=0.5):
    """Flat strip of `width` m along a polyline, 3 cm above the ground, so a footpath reads in the picture."""
    points, verts, faces = _resample(points, step), [], []
    for i, (x, y) in enumerate(points):
        a, b = points[max(i - 1, 0)], points[min(i + 1, len(points) - 1)]
        d = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        nx, ny = -(b[1] - a[1]) / d * width / 2, (b[0] - a[0]) / d * width / 2
        for sx, sy in ((x - nx, y - ny), (x + nx, y + ny)):
            verts.append((sx, sy, (drop(sx, sy) or 0.0) + 0.03))
        if i:
            faces.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    return verts, faces


PATH_CLEAR_M = 2.5  # free ground on each side of a path: scattered trees stay out of it


def path_corridor(points, width, step=2.0):
    """Keep-out boxes [x0, y0, x1, y1] along a path, so the view down the path stays open."""
    r = width / 2 + PATH_CLEAR_M
    return [[x - r, y - r, x + r, y + r] for x, y in _resample(points, step)]


def _bark_layer(generated, species):
    return f"{generated}::bark::{species['bark']}" if species.get("bark") else f"{generated}::bark"


def ground_smooth(g, drop):
    """Smooth ground skin over a stepped (terraced) terrain: grid heights, max filter, then box blur, both of
    radius_m. The result is never below the terrain. Returns (vertices, faces, z(x, y) or None off the skin)."""
    x0, y0, x1, y1 = g["area"]
    c, r = g.get("cell_m", 1.0), max(1, round(g.get("radius_m", 2.0) / g.get("cell_m", 1.0)))
    nx, ny = int((x1 - x0) / c) + 1, int((y1 - y0) / c) + 1
    raw = [[drop(x0 + i * c, y0 + j * c) for i in range(nx)] for j in range(ny)]

    def window(grid, j, i, f):
        vals = [grid[b][a] for b in range(max(0, j - r), min(ny, j + r + 1))
                for a in range(max(0, i - r), min(nx, i + r + 1)) if grid[b][a] is not None]
        return f(vals) if vals and grid[j][i] is not None else None
    top = [[window(raw, j, i, max) for i in range(nx)] for j in range(ny)]
    h = [[window(top, j, i, lambda v: sum(v) / len(v)) for i in range(nx)] for j in range(ny)]
    verts, faces, idx = [], [], {}
    for j in range(ny):
        for i in range(nx):
            if h[j][i] is not None:
                idx[j, i] = len(verts)
                verts.append((x0 + i * c, y0 + j * c, h[j][i] + 0.02))
    for j in range(ny - 1):
        for i in range(nx - 1):
            q = [idx.get(k) for k in ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))]
            if None not in q:
                faces.append(tuple(q))

    def z(x, y):
        u, v = (x - x0) / c, (y - y0) / c
        i, j = int(u), int(v)
        if not (0 <= i < nx - 1 and 0 <= j < ny - 1) or None in (h[j][i], h[j][i + 1], h[j + 1][i], h[j + 1][i + 1]):
            return None
        fu, fv = u - i, v - j
        return ((h[j][i] * (1 - fu) + h[j][i + 1] * fu) * (1 - fv) + (h[j + 1][i] * (1 - fu) + h[j + 1][i + 1] * fu) * fv) + 0.02
    return verts, faces, z


def build(scene, data, keep_out, drop, generated="3BODY RENDER", instanced=None):
    """All extras of a spec scene as [(layer, vertices, faces)], plus counts. drop(x, y) gives the ground z or None.
    keep_out: boxes [x0, y0, x1, y1] that the backend measured around the keep_clear layers.
    instanced {"trees": {species}, "people": bool}: those get no mesh; made["instances"] lists their points
    ({kind, species?, at [x, y, z], seed}) so the backend places library assets there."""
    meshes, made = [], {"trees": 0, "ground_cover": 0, "people": 0}
    inst = instanced or {}
    if inst:
        made["instances"] = []
    if scene.get("ground_smooth"):
        vs, fs, skin = ground_smooth(scene["ground_smooth"], drop)
        meshes.append((f"{generated}::ground", vs, fs))
        drop = (lambda d: lambda x, y: skin(x, y) if skin(x, y) is not None else d(x, y))(drop)
    t = scene.get("trees")
    if t:
        seed, p = t.get("seed", 0), scene.get("path")
        clear = list(keep_out) + t.get("clear_boxes", []) + (path_corridor(p["points"], p["width_m"]) if p else [])
        # trees.at: fixed trunks first (they frame the view), then the seeded scatter
        for i, (x, y) in enumerate([tuple(a) for a in t.get("at", [])] + scatter(t["area"], t["spacing_m"], clear, seed)):
            z = drop(x, y)
            if z is None:
                continue
            name = t["species"][i % len(t["species"])]
            made["trees"] += 1
            if name in inst.get("trees", ()):
                made["instances"].append({"kind": "tree", "species": name, "at": [x, y, z], "seed": seed + i})
                continue
            species = data["trees"][name]
            for part, (vs, fs) in tree(species, (x, y, z - 0.3), seed + i).items():
                meshes.append((_bark_layer(generated, species) if part == "bark" else f"{generated}::{part}", vs, fs))
    g = scene.get("ground_cover")
    if g:
        vs, fs = ground_cover(g["area"], g["per_m2"], g.get("seed", 0), tuple(g.get("height_m", (0.12, 0.45))))
        tv, tf, p = [], [], scene.get("path")
        bare = path_corridor(p["points"], p["width_m"] - 2 * PATH_CLEAR_M + 0.4, 0.5) if p else []
        for k in range(0, len(fs), BLADES):
            x, y = vs[fs[k][0]][:2]
            z = drop(x, y)
            if z is None or any(a <= x <= c and b <= y <= d for a, b, c, d in bare):
                continue
            for f in fs[k:k + BLADES]:
                tf.append(tuple(range(len(tv), len(tv) + len(f))))
                tv += [(vs[j][0], vs[j][1], vs[j][2] + z - 0.03) for j in f]
            made["ground_cover"] += 1
        if tf:
            meshes.append((f"{generated}::ground_cover", tv, tf))
    p = scene.get("path")
    if p:
        meshes.append((f"{generated}::path", *path_strip(p["points"], p["width_m"], drop)))
    for k, (x, y) in enumerate(scene.get("people", [])):
        z = drop(x, y)
        if z is not None and inst.get("people"):
            made["instances"].append({"kind": "person", "at": [x, y, z], "seed": k})
            made["people"] += 1
        elif z is not None:
            meshes.append((f"{generated}::people", *person((x, y, z))))
            made["people"] += 1
    return meshes, made
