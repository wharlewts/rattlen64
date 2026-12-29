"""Exercise report validation against a published, immutable release fixture."""
import json
import unittest
from pathlib import Path

from check_dashboard import ROOT, validate, validate_modules


class DashboardTests(unittest.TestCase):
    def test_current_kernel_inventory(self):
        report = json.loads((ROOT.parent/'docs/validation/console-audit.json').read_bytes())
        replay = report['replay']
        validate_modules(replay)
        with self.assertRaises(ValueError):
            validate_modules(dict(replay, checked=replay['checked'] + 1))
        for value in (None, True, 0, -1, 1.0):
            modules = dict(replay['modules'])
            name = 'rattlen64_n64.typing.cache'
            if value is None:
                modules['unknown'] = modules.pop(name)
            else:
                modules[name] = value
            with self.assertRaises(ValueError):
                validate_modules(dict(replay, modules=modules, checked=sum(modules.values())))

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

    def test_digest_tracks_both_source_and_standalone_tests(self):
        from replay_core import tree_digest
        from tempfile import TemporaryDirectory
        import shutil
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / "crates"
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("target"))
            original = tree_digest(copy)
            for name in ("bits/tests/diff_softfloat.py", "bits/src/lib.rt"):
                path = copy / name
                contents = path.read_bytes()
                path.write_bytes(contents + b"\n")
                self.assertNotEqual(tree_digest(copy), original)
                path.write_bytes(contents)
                self.assertEqual(tree_digest(copy), original)
