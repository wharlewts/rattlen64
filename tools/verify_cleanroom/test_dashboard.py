"""Exercise report validation against a published, immutable release fixture."""
import json
import unittest
from pathlib import Path

from check_dashboard import ROOT, validate


class DashboardTests(unittest.TestCase):
    def test_negative_controls(self):
        path = ROOT.parent/'docs/validation/window46.json'
        report = json.loads(path.read_text())
        # Use the historical inventory here so developing new contracts does
        # not require publishing a fresh release to run unit tests.
        inventory = report['inventory'].copy()
        validate(report, inventory)
        for section, key, value in [
            ('audit', 'mutations_skipped', True),
            ('audit', 'mutants_killed', 0),
            ('audit', 'hygiene_violations', False),
            ('inventory', 'annotated', 0),
            ('replay', 'crates_sha256', 'stale'),
            ('replay', 'allowed_axioms', ['extra']),
            ('replay', 'kernels', ['new']),
            ('replay', 'checked', 0),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**report, section: {**report[section], key: value}}, inventory)
        with self.assertRaises(ValueError):
            validate({**report, 'rejected': report['rejected'][:-1]}, inventory)

    def test_fixture_only_change(self):
        from check_dashboard import recorded_digest, RECORDED_TREE, SYNTHETIC_TREE
        from replay_core import tree_digest
        from tempfile import TemporaryDirectory
        import shutil
        if tree_digest(ROOT) != SYNTHETIC_TREE:
            self.skipTest("requires the synthetic fixture release")
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / "crates"
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("target"))
            self.assertEqual(recorded_digest(copy), RECORDED_TREE)
            (copy / "bits/tests/diff_softfloat.py").write_text("different")
            self.assertNotEqual(tree_digest(copy), SYNTHETIC_TREE)
            (copy / "bits/src/lib.rt").write_text("different")
            self.assertNotEqual(recorded_digest(copy), RECORDED_TREE)
