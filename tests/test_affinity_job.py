"""affinity_job.py: handoff.json -> staged files + Affinity script args; a bad handoff -> exit 2.

    py -3 tests/test_affinity_job.py
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/3body-affinity/scripts/affinity_job.py"


class AffinityJob(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "t.af").write_bytes(b"template")
        (self.dir / "cut.pdf").write_bytes(b"%PDF-1.7")
        call = {"source": "rhino", "layer": "L", "material": "teak", "text": "Slats"}
        self.h = {"version": 1, "view": "Detail", "sheet_mm": [594, 420], "scale": 50, "pdf": str(self.dir / "cut.pdf"),
                  "drawing_bbox_mm": [146, 80, 472, 337], "materials": ["teak"], "panels": [], "zones": [],
                  "callouts": [dict(call, rhino_id="a", anchor_mm=[300, 270]), dict(call, rhino_id="b", anchor_mm=[280, 180])],
                  "assets": {"root": str(self.dir), "template": str(self.dir / "t.af"), "frame": "Kop"}, "extras": []}

    def tearDown(self):
        self.tmp.cleanup()

    def run_job(self, *extra):
        (self.dir / "h.json").write_text(json.dumps(self.h), encoding="utf-8")
        done = subprocess.run([sys.executable, str(SCRIPT), "--handoff", str(self.dir / "h.json"),
                               "--stage", str(self.dir / "desk"), *extra], capture_output=True, text=True)
        return done.returncode, json.loads(done.stdout)

    def test_handoff_becomes_script_args_and_staged_copies(self):
        code, out = self.run_job()
        self.assertEqual(code, 0, out)
        stage = self.dir / "desk/Detail"
        self.assertEqual((stage / "Detail.af").read_bytes(), b"template")
        self.assertTrue((stage / "cut.pdf").is_file())
        first = (stage / "job.js").read_text(encoding="utf-8").split("\n", 1)[0]
        job = json.loads(first.removeprefix("const JOB = ").removesuffix(";"))
        self.assertEqual((job["folder"], job["document"], job["drawing"]), ("Detail", "Detail.af", "cut.pdf"))
        self.assertEqual([n["at"][1] for n in job["notes"]], [150, 240])     # handoff y up -> sheet y down, top to bottom
        self.assertEqual((job["keep_layers"], job["clip_mm"]), (["Kop"], [[146, 83, 326, 257]]))
        self.assertNotIn("shades", job)                                      # nothing hand-placed, nothing extra
        if shutil.which("node"):                                 # the script Affinity gets must parse
            parsed = subprocess.run(["node", "--check", str(stage / "job.js")], capture_output=True, text=True)
            self.assertEqual(parsed.returncode, 0, parsed.stderr)

    def test_existing_document_is_not_overwritten_without_force(self):
        self.run_job()
        (self.dir / "desk/Detail/Detail.af").write_bytes(b"edited by user")
        self.assertEqual(self.run_job()[0], 2)
        self.assertEqual((self.dir / "desk/Detail/Detail.af").read_bytes(), b"edited by user")
        self.assertEqual(self.run_job("--force")[0], 0)

    def test_dry_run_writes_nothing(self):
        self.assertEqual(self.run_job("--dry-run")[0], 0)
        self.assertFalse((self.dir / "desk").exists())

    def test_element_without_rhino_id_exits_2(self):          # the checker gates the job
        self.h["callouts"][0]["rhino_id"] = ""
        code, out = self.run_job()
        self.assertEqual(code, 2)
        self.assertIn("no Rhino id", out["question"])

    def test_unrequested_extra_exits_2(self):
        self.h["extras"] = ["trees"]
        self.assertIn("trees", self.run_job()[1]["question"])

    def test_notes_too_close_are_spread_not_refused(self):
        self.h["callouts"][0]["anchor_mm"] = [300, 190]
        code, out = self.run_job()
        self.assertEqual(code, 0, out)
        job = json.loads((self.dir / "desk/Detail/job.js").read_text(encoding="utf-8").split("\n", 1)[0]
                         .removeprefix("const JOB = ").removesuffix(";"))
        rows = [n["text_at"][1] for n in job["notes"]]
        self.assertGreaterEqual(rows[1] - rows[0], 7)

    def test_panel_marker_is_a_short_orthogonal_leader_and_no_title_bar_unless_asked(self):
        self.h["panels"] = [{"source": "rhino", "rhino_id": "cut:d-A", "bbox_mm": [480, 250, 560, 330], "scale": 10,
                             "tag": "A", "anchor_mm": [380, 300]}]
        code, out = self.run_job()
        self.assertEqual(code, 0, out)
        read = lambda: json.loads((self.dir / "desk/Detail/job.js").read_text(encoding="utf-8").split(chr(10), 1)[0]
                                  .removeprefix("const JOB = ").removesuffix(";"))
        job = read()
        (mark,) = [n for n in job["notes"] if n["label"] == "A"]
        self.assertEqual(mark["at"], [380, 120])
        self.assertTrue(all(p[0] == q[0] or p[1] == q[1] for p, q in zip(mark["route"], mark["route"][1:])))
        self.assertEqual(sorted(n["label"] for n in job["notes"]), ["01  Slats", "02  Slats", "A"])
        self.assertIs(job["title_bar"], False)
        (self.dir / "spec.json").write_text(json.dumps({"title_bar": True}), encoding="utf-8")
        self.assertEqual(self.run_job("--spec", str(self.dir / "spec.json"), "--force")[0], 0)
        self.assertIs(read()["title_bar"], True)


if __name__ == "__main__":
    unittest.main()
