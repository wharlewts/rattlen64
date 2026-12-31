"""Validate each contract snapshot independently of later line moves."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

from prove_repeat_lw import (
    EXTENDED, PRESERVED, SEEDED_REPLAY, WAVE5, WAVE9, ROOT, HERE,
    change_version, materialize, tree_digest,
)

sys.path.insert(0, str(ROOT / 'tools/verify_cleanroom'))
from check_dashboard import validate, validate_modules
from proof_jobs import write_inventory


class Archives(unittest.TestCase):
    def test_replay(self):
        with TemporaryDirectory() as tmp:
            for key, version in [('dirty', EXTENDED), ('preserve', PRESERVED)]:
                folder = Path(tmp) / key
                tree = materialize(folder, version)
                report = json.loads((HERE / f'repeat-{key}-audit.json').read_bytes())
                validate(report, write_inventory(tree, folder))
                validate_modules(report['replay'])
                self.assertEqual(tree_digest(tree), version)

    def test_seeded_round_trip(self):
        with TemporaryDirectory() as tmp:
            tree = materialize(Path(tmp), WAVE5)
            self.assertEqual(tree_digest(tree), WAVE5)
            change_version(tree, WAVE5, WAVE9)
            change_version(tree, WAVE9, SEEDED_REPLAY)
            self.assertEqual(tree_digest(tree), SEEDED_REPLAY)

    def test_release(self):
        self.assertEqual(tree_digest(ROOT / 'crates'), SEEDED_REPLAY)
        matrix = json.loads((HERE / 'repeat-matrix.json').read_bytes())
        self.assertEqual(matrix['jobs'], 336)
        self.assertEqual(matrix['passed'], 336)
        self.assertEqual(matrix['changes'], {})
        self.assertEqual(len(set(matrix['runners'])), 2)
        for digest in matrix['runners']:
            self.assertRegex(digest, r'^[a-f0-9]{64}$')
