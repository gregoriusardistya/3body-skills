"""Portable CLI regressions. Build synthetic identifiers at runtime only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PAIRS = [('reconcile_estimate', 'basic'), ('compare_options', 'options')]


class Cli(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix='neutral folder ')
        self.addCleanup(work.cleanup)
        self.dir = Path(work.name)
        self.path = self.dir / 'data.json'

    def call(self, tool, *args):
        return subprocess.run([sys.executable, '-B', '-S', str(ROOT/'scripts'/(tool+'.py')),
                               *args], cwd=self.dir, text=True, capture_output=True, timeout=8)

    def reject(self, p):
        self.assertEqual(p.returncode, 2)
        self.assertFalse(p.stdout)
        self.assertIn('error', json.loads(p.stderr))
        self.assertNotIn(self.dir.name, p.stderr)

    def test_missing_does_not_echo_home(self):
        for tool, _ in PAIRS:
            with self.subTest(tool=tool):
                self.reject(self.call(tool, self.path))

    def test_bad_inputs(self):
        for tool, sample in PAIRS:
            raw = (ROOT/'tests/fixtures'/(sample+'.json')).read_text(encoding='utf8')
            for data in [raw.replace('"schema_version": 1', '"schema_version": true'),
                         '{"schema_version": 0,'+raw[1:], raw[:-4], 'null']:
                with self.subTest(tool=tool):
                    self.path.write_text(data, encoding='utf8')
                    self.reject(self.call(tool, self.path))

    def test_hard_link_cannot_replace_input(self):
        for tool, sample in PAIRS:
            src = (ROOT/'tests/fixtures'/(sample+'.json')).read_bytes()
            self.path.write_bytes(src)
            alias = self.dir/(tool+'.json')
            try:
                os.link(self.path, alias)
            except OSError:
                self.skipTest('No hard links on this filesystem')
            with self.subTest(tool=tool):
                self.reject(self.call(tool, self.path, '--output', alias))
                self.assertEqual(src, self.path.read_bytes())

    def test_portable_mode(self):
        for tool, sample in PAIRS:
            data = json.loads((ROOT/'tests/fixtures'/(sample+'.json')).read_text(encoding='utf8'))
            self.path.write_text(json.dumps(data), encoding='utf8')
            out = self.dir/'out.json'
            self.assertEqual(self.call(tool,self.path,'--portable','--output',out).returncode,0)
            clean = out.read_bytes()
            for path in ['X'+':'+chr(92)+'Somewhere', '/'+'Users'+'/Example',
                         'file'+':'+3*'/'+'folder', 2*chr(92)+'server'+chr(92)+'share',
                         'person'+'@'+'example.org', 'folder '+chr(88)+'%3A%5Csomewhere']:
                with self.subTest(tool=tool):
                    data['options' if sample=='options' else 'resources'][0]['source_ref'] = path
                    self.path.write_text(json.dumps(data), encoding='utf8')
                    self.reject(self.call(tool,self.path,'--portable','--output',out))
                    self.assertEqual(out.read_bytes(), clean)
