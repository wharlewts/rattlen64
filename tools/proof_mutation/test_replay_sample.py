"""Preserve the original statement even in functions with duplicate source lines."""
from pathlib import Path
import tempfile
import unittest

from replay_sample import bodies, site


class Replay(unittest.TestCase):
    def test_body_identity(self):
        src = 'fn f(x: u32) {\n    step(x);\n    step(x);\n}\n'
        changed = src.replace(') {', ')\n    ensures { true }\n{', 1)
        self.assertEqual(bodies(src)[2], bodies(changed)[4])
        self.assertNotEqual(bodies(src)[2], bodies(changed)[5])
        self.assertNotEqual(bodies(src)[2], bodies(src.replace('fn f', 'fn g'))[2])

    def test_moved_comments_preserve_duplicate_order(self):
        src = 'fn f() {\n    step();\n    // Note\n    step();\n}\n'
        clean = src.replace('    // Note\n', '')
        self.assertEqual(bodies(src)[4], bodies(clean)[3])
        self.assertNotEqual(bodies(src)[4], bodies(clean)[2])
        self.assertNotEqual(bodies(src)[4], bodies(src.replace('// Note', 'other();'))[4])

    def test_no_stale_cache(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            row = dict(file='file.rt', line=2)
            p = root / row['file']
            p.write_text('fn f() {\n    first();\n    step();\n}\n')
            first = site(root, row)
            self.assertIsNotNone(first)
            p.write_text(p.read_text().replace('step', 'skip'))
            self.assertNotEqual(first, site(root, row))
