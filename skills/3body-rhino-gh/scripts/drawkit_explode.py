"""Pure rules of the exploded view (no Rhino): which part owns a Rhino id, how far each part moves, which layers are clones.

Parts are boxes (lo, hi) read from Rhino. Offsets are computed, never typed: the parts are stacked along the axis
in model order, so no two moved boxes intersect. A layer pair that holds the same geometry is a pair of design
alternatives; drawing both prints every shared piece twice, so the caller must choose one.
"""


def overlap(a, b):
    """True when two boxes (lo, hi) share volume; touching faces do not count."""
    return all(a[0][i] < b[1][i] and b[0][i] < a[1][i] for i in range(3))


def offsets(boxes, axis, gap):
    """One offset per box along `axis` so that the moved boxes are `gap` apart. The lowest box stays in place."""
    i = "xyz".index(axis)
    out, top = [0.0] * len(boxes), None
    for n in sorted(range(len(boxes)), key=lambda k: boxes[k][0][i]):
        lo, hi = boxes[n][0][i], boxes[n][1][i]
        out[n] = 0.0 if top is None else max(0.0, top + gap - lo)
        top = hi + out[n]
    return out


def assign(items, groups):
    """{rhino id: group index} from (id, layer path, object name) items; the first matching group wins.
    A group without "names" takes every item of its layers, so it works as the catch-all after the named ones."""
    placed = {}
    for oid, layer, name in items:
        if oid in placed:
            continue
        for n, g in enumerate(groups):
            on_layer = any(layer == p or layer.startswith(p + "::") for p in g["layers"])
            if on_layer and ("names" not in g or name in g["names"]):
                placed[oid] = n
                break
    return placed


def clones(signatures, share=0.25):
    """Layer pairs where at least `share` of the smaller layer's pieces (type, rounded box, name) also sit on the other."""
    pairs = []
    names = sorted(signatures)
    for a in names:
        for b in names[names.index(a) + 1:]:
            small = min(len(signatures[a]), len(signatures[b]))
            if small and len(signatures[a] & signatures[b]) >= share * small:
                pairs.append((a, b))
    return pairs
