"""affinity_job.py: spec -> staged files + Affinity script args; missing assets.root -> exit 2.

    py -3 tests/test_affinity_job.py
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/3body-drafter/scripts/affinity_job.py"


class AffinityJob(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "assets/Templates").mkdir(parents=True)
        (self.dir / "assets/Templates/t.af").write_bytes(b"template")
        (self.dir / "cut.pdf").write_bytes(b"%PDF-1.7")
        note = {"head": "Slats", "text": ["teak"]}
        self.spec = {"assets": {"root": str(self.dir / "assets")}, "presentation": {
            "name": "Detail", "drawing": str(self.dir / "cut.pdf"), "column_mm": 465,
            "clip_mm": [146, 80, 326, 257], "font": {"head": "Bahnschrift-SemiBold", "body": "Garamond-Italic"},
            "notes": [dict(note, at=[300, 270]), dict(note, at=[280, 180])]}}

    def tearDown(self):
        self.tmp.cleanup()

    def run_job(self, *extra):
        (self.dir / "spec.json").write_text(json.dumps(self.spec), encoding="utf-8")
        done = subprocess.run([sys.executable, str(SCRIPT), "--spec", str(self.dir / "spec.json"),
                               "--stage", str(self.dir / "desk"), *extra], capture_output=True, text=True)
        return done.returncode, json.loads(done.stdout)

    def test_spec_becomes_script_args_and_staged_copies(self):
        code, out = self.run_job()
        self.assertEqual(code, 0, out)
        stage = self.dir / "desk/Detail"
        self.assertEqual((stage / "Detail.af").read_bytes(), b"template")
        self.assertTrue((stage / "cut.pdf").is_file())
        first = (stage / "job.js").read_text(encoding="utf-8").split("\n", 1)[0]
        job = json.loads(first.removeprefix("const JOB = ").removesuffix(";"))
        self.assertEqual((job["folder"], job["document"], job["drawing"]), ("Detail", "Detail.af", "cut.pdf"))
        self.assertEqual([n["at"][1] for n in job["notes"]], [180, 270])     # top to bottom: no crossing leaders
        self.assertEqual(job["keep_layers"], ["Kop"])
        self.assertEqual(job["clip_mm"], [146, 80, 326, 257])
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

    def test_missing_assets_root_exits_2_with_the_question(self):
        del self.spec["assets"]
        code, out = self.run_job()
        self.assertEqual(code, 2)
        self.assertIn("assets.root", out["question"])

    def test_missing_clip_exits_2(self):                         # else the Rhino lines overrun the view
        del self.spec["presentation"]["clip_mm"]
        self.assertIn("clip_mm", self.run_job()[1]["question"])

    def test_notes_too_close_exit_2(self):
        self.spec["presentation"]["notes"][0]["at"] = [300, 190]
        code, out = self.run_job()
        self.assertEqual(code, 2)
        self.assertIn("22 mm", out["question"])


if __name__ == "__main__":
    unittest.main()
