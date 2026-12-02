"""affinity_layout.py - route the callout column of a drafted sheet; pure geometry, no Affinity, no file reads.

Sheet mm, y down. Every anchor comes from the handoff. A leader runs from its anchor straight to the right edge
of the drawing window (the only run that may lie inside it), jogs in the gap, and ends at its note in one column.
leader_faults() is the gate: a leader that crosses the window, a panel, or another leader is refused."""

HEAD_MM = 4.0                 # note head size; caps are CAP_RATIO of it (ISO floor 2.5 mm)
CAP_RATIO = 0.7
ROW_MM = 7.0                  # least distance between two note rows
JOG_MM = 1.2                  # spacing of the vertical jogs in the gap
CHAR_MM = 0.62 * HEAD_MM      # text width per character (estimate for the clash check)
DOT_GAP_MM = 2.0              # leader stops this far before its text
LEADER_MAX_MM = 40.0          # longest leader without a stated reason
CLEAR_MM = 2.0                # leaders keep this far from a panel frame


def _orient(p, q, r):
    return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])


def _within(p, q, r):
    return min(p[0], q[0]) <= r[0] <= max(p[0], q[0]) and min(p[1], q[1]) <= r[1] <= max(p[1], q[1])


def touches(a, b, c, d):
    """Closed segments ab and cd share a point."""
    o1, o2, o3, o4 = _orient(a, b, c), _orient(a, b, d), _orient(c, d, a), _orient(c, d, b)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return True
    return any(o == 0 and _within(p, q, r) for o, p, q, r in ((o1, a, b, c), (o2, a, b, d), (o3, c, d, a), (o4, c, d, b)))


def enters(a, b, box):
    """Segment ab runs through the open interior of box (a run along its edge does not count)."""
    t0, t1 = 0.0, 1.0
    for lo, hi, p, d in ((box[0], box[2], a[0], b[0] - a[0]), (box[1], box[3], a[1], b[1] - a[1])):
        if d == 0:
            if not lo < p < hi:
                return False
            continue
        s, e = sorted(((lo - p) / d, (hi - p) / d))
        t0, t1 = max(t0, s), min(t1, e)
    return t1 - t0 > 1e-9


def leader_faults(routes, box, panels):
    """Faults of a set of leader polylines (first point = anchor); empty list = clean."""
    faults = []
    for r in routes:
        segs = list(zip(r, r[1:]))
        if any(p[0] != q[0] and p[1] != q[1] for p, q in segs):
            faults.append(f"leader at {r[0]} is not orthogonal")
        if any(enters(p, q, box) for p, q in segs[1:]):
            faults.append(f"leader at {r[0]} crosses the drawing window")
        if any(enters(p, q, pn) for p, q in segs for pn in panels):
            faults.append(f"leader at {r[0]} crosses a detail panel")
    for i, a in enumerate(routes):
        for b in routes[i + 1:]:
            if any(touches(p, q, s, t) for p, q in zip(a, a[1:]) for s, t in zip(b, b[1:])):
                faults.append(f"leaders at {a[0]} and {b[0]} cross")
    return faults


def layout(anchors, box, panels):
    """anchors: [(head, (x, y))]. Returns {"head_mm", "column_mm", "notes": [{head, at, route, text_at}]}.
    ValueError (a question for the owner) when the notes do not fit beside the drawing."""
    order = sorted(anchors, key=lambda a: (a[1][1], a[1][0]))
    n, x1 = len(order), box[2]
    column = x1 + JOG_MM * (n + 1) + DOT_GAP_MM       # one jog slot per note: the column hugs the drawing
    width = max((len(h) + 4) * CHAR_MM for h, _ in order) if order else 0
    top, bottom = box[1], box[3] - 2.0
    for p in panels:                                   # a panel beside the column pushes the notes below it
        if p[0] < column + width and column < p[2] and p[3] > top and p[1] < bottom:
            top = max(top, p[3] + ROW_MM)
    if top + ROW_MM * (n - 1) > bottom:
        raise ValueError(f"{n} notes need {ROW_MM * (n - 1):.0f} mm beside the drawing, only {bottom - top:.0f} mm is free.")
    slots, prev = [], top - ROW_MM
    for _, (_, ay) in order:
        prev = max(ay, prev + ROW_MM, top)
        slots.append(prev)
    for i in range(n - 1, -1, -1):                     # push back up when the last rows pass the bottom
        slots[i] = min(slots[i], bottom - ROW_MM * (n - 1 - i))
    clear = [[p[0] - CLEAR_MM, p[1] - CLEAR_MM, p[2] + CLEAR_MM, p[3] + CLEAR_MM] for p in panels]
    notes, routes, report = [], [], []
    for (head, (ax, ay)), sy in zip(order, slots):
        # A note pushed down takes the outer jog, so notes below it can drop inside its jog without crossing.
        for k in (range(n + 1, 0, -1) if sy > ay else range(1, n + 2)):
            jx = x1 + JOG_MM * k
            pts = [(ax, ay), (x1, ay), (jx, ay), (jx, sy), (column - DOT_GAP_MM, sy)]
            pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
            if not leader_faults(routes + [pts], box, clear):
                break
        else:
            raise ValueError(f"no free route for '{head}'. Move its anchor.")
        routes.append(pts)
        length = sum(abs(q[0] - p[0]) + abs(q[1] - p[1]) for p, q in zip(pts, pts[1:]))
        notes.append({"head": head, "at": [ax, ay], "route": [list(p) for p in pts], "text_at": [column, sy], "text": [],
                      "length_mm": round(length, 2)})
        if length > LEADER_MAX_MM:
            report.append({"head": head, "length_mm": round(length, 1), "why": f"its anchor lies {x1 - ax:.0f} mm inside the "
                           "drawing window and leaders run horizontally; move the anchor nearer the edge or accept"})
    return {"head_mm": HEAD_MM, "column_mm": column, "notes": notes, "report": report}
