"""Callout routing for the Affinity sheet: orthogonal leaders that leave the drawing window once and never cross."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/3body-affinity/scripts"))
import affinity_layout as lay  # noqa: E402

SHEET_H = 420
BOX = [51.0, 69.0, 391.0, 329.0]                       # top-down sheet mm (handoff y-up 91..351)
PANEL = [408.0, 18.0, 568.0, 178.0]
# Anchors as the pilot sheet gives them (top-down): spread over the window, two of them 1.6 mm apart.
ANCHORS = [("Sayap kisi kayu", (86.8, 84.6)), ("Kaca", (69.0, 186.2)), ("Dinding altar", (208.5, 291.9)),
           ("Salib", (213.2, 202.9)), ("Altar", (288.0, 302.9)), ("Panti imam", (293.0, 320.4)), ("Lantai", (66.0, 322.0))]


def orient(p, q, r):
    return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])


def touch(a, b, c, d):                                  # independent of the module: closed segments share a point
    def on(p, q, r):
        return min(p[0], q[0]) <= r[0] <= max(p[0], q[0]) and min(p[1], q[1]) <= r[1] <= max(p[1], q[1])
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return True
    return any(o == 0 and on(*pq, r) for o, pq, r in
               ((o1, (a, b), c), (o2, (a, b), d), (o3, (c, d), a), (o4, (c, d), b)))


def into(a, b, box, eps=1e-6):                          # the segment runs through the open box
    n = 50
    return any(box[0] + eps < a[0] + (b[0] - a[0]) * i / n < box[2] - eps and
               box[1] + eps < a[1] + (b[1] - a[1]) * i / n < box[3] - eps for i in range(n + 1))


class Layout(unittest.TestCase):
    def setUp(self):
        self.out = lay.layout(ANCHORS, BOX, [PANEL])
        self.routes = [n["route"] for n in self.out["notes"]]

    def test_every_anchor_is_the_start_of_one_orthogonal_leader(self):
        self.assertEqual({tuple(r[0]) for r in self.routes}, {a for _, a in ANCHORS})
        for r in self.routes:
            for p, q in zip(r, r[1:]):
                self.assertTrue(p[0] == q[0] or p[1] == q[1], f"diagonal leader {p}->{q}")

    def test_leaders_leave_the_window_once_and_never_cross_it(self):
        for r in self.routes:
            self.assertGreaterEqual(r[1][0], BOX[2], "the first run must reach the window edge")
            for p, q in zip(r[1:], r[2:]):
                self.assertFalse(into(p, q, BOX), f"leader {r[0]} runs through the drawing window")

    def test_no_two_leaders_touch(self):
        for i, a in enumerate(self.routes):
            for b in self.routes[i + 1:]:
                for p, q in zip(a, a[1:]):
                    for s, t in zip(b, b[1:]):
                        self.assertFalse(touch(p, q, s, t), f"{a[0]} and {b[0]} cross")

    def test_column_is_on_one_side_clear_of_the_panel_with_readable_text(self):
        col = {n["text_at"][0] for n in self.out["notes"]}
        self.assertEqual(len(col), 1)
        self.assertGreater(col.pop(), BOX[2])
        self.assertGreaterEqual(self.out["head_mm"] * lay.CAP_RATIO, 2.5)
        ys = [n["text_at"][1] for n in self.out["notes"]]
        self.assertEqual(ys, sorted(ys))
        self.assertTrue(all(b - a >= lay.ROW_MM - 1e-6 for a, b in zip(ys, ys[1:])))
        for n in self.out["notes"]:
            for p, q in zip(n["route"], n["route"][1:]):
                self.assertFalse(into(p, q, PANEL) or touch(p, q, (PANEL[0], PANEL[1]), (PANEL[0], PANEL[3])))
            x, y = n["text_at"]
            self.assertFalse(PANEL[0] < x + 30 and x < PANEL[2] and PANEL[1] < y < PANEL[3], "text over the panel")

    def test_checker_flags_a_leader_through_the_window_and_two_that_cross(self):
        through = [[(86.8, 84.6), (391.0, 84.6), (391.0, 100.0), (300.0, 100.0), (300.0, 150.0), (400.0, 150.0)]]
        self.assertTrue(any("window" in f for f in lay.leader_faults(through, BOX, [])))
        a = [(100.0, 100.0), (391.0, 100.0), (395.0, 100.0), (395.0, 160.0), (405.0, 160.0)]
        b = [(120.0, 140.0), (391.0, 140.0), (398.0, 140.0), (398.0, 120.0), (405.0, 120.0)]
        self.assertTrue(any("cross" in f for f in lay.leader_faults([a, b], BOX, [])))
        self.assertEqual(lay.leader_faults(self.routes, BOX, [PANEL]), [])

    def test_jogs_keep_clear_of_a_panel_and_long_leaders_are_reported_with_a_reason(self):
        padded = [PANEL[0] - 3.5, PANEL[1] - 3.5, PANEL[2] + 3.5, PANEL[3] + 3.5 + 8]
        wide = [padded[0] - 2, padded[1] - 2, padded[2] + 2, padded[3] + 2]
        self.assertEqual(lay.leader_faults(self.routes, BOX, [wide]), [])           # 2 mm clear of the panel frame
        for n in self.out["notes"]:
            self.assertAlmostEqual(n["length_mm"], sum(abs(q[0] - p[0]) + abs(q[1] - p[1]) for p, q in zip(n["route"], n["route"][1:])), 2)
        why = {r["head"]: r["why"] for r in self.out["report"]}
        for n in self.out["notes"]:
            self.assertTrue(n["length_mm"] <= lay.LEADER_MAX_MM or why.get(n["head"]), f"{n['head']} is long without a reason")
        self.assertIn("Kaca", why)                      # anchor 320 mm inside the window: reported, not hidden
        self.assertLess(self.out["column_mm"] - BOX[2], 25)     # the column sits next to the drawing

    def test_crowded_notes_are_pushed_apart_and_none_is_lost(self):
        crowd = [(f"N{i}", (100.0 + i, 200.0 + i * 0.5)) for i in range(6)]
        notes = lay.layout(crowd, BOX, [])["notes"]
        self.assertEqual(len(notes), 6)
        ys = [n["text_at"][1] for n in notes]
        self.assertTrue(all(b - a >= lay.ROW_MM - 1e-6 for a, b in zip(ys, ys[1:])))

    def test_no_room_for_the_notes_is_a_question(self):
        many = [(f"N{i}", (100.0, 70.0 + i * 5)) for i in range(40)]
        with self.assertRaises(ValueError):
            lay.layout(many, BOX, [])


if __name__ == "__main__":
    unittest.main()
