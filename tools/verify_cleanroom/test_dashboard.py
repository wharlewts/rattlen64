"""Exercise report validation against a published, immutable release fixture."""
import json
import unittest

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
