"""Validate each contract snapshot independently of later line moves."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

from prove_repeat_lw import (
    CONTRACT_HARDENING, EXTENDED, FLASHRAM_VIBANK, PRESERVED, RDP_SHADING, SEEDED_REPLAY, TEXTURE_SAMPLING, WAVE5, WAVE9, ROOT, HERE,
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
            change_version(tree, SEEDED_REPLAY, TEXTURE_SAMPLING)
            self.assertEqual(tree_digest(tree), TEXTURE_SAMPLING)
            change_version(tree, TEXTURE_SAMPLING, CONTRACT_HARDENING)
            self.assertEqual(tree_digest(tree), CONTRACT_HARDENING)
            change_version(tree, CONTRACT_HARDENING, RDP_SHADING)
            self.assertEqual(tree_digest(tree), RDP_SHADING)
            change_version(tree, RDP_SHADING, FLASHRAM_VIBANK)
            self.assertEqual(tree_digest(tree), FLASHRAM_VIBANK)

    def test_transition_guards(self):
        for current, previous, name in (
            (TEXTURE_SAMPLING, SEEDED_REPLAY, 'texture-sampling.patch'),
            (CONTRACT_HARDENING, TEXTURE_SAMPLING, 'contract-hardening.patch'),
            (FLASHRAM_VIBANK, RDP_SHADING, 'flashram-vibank.patch'),
            (RDP_SHADING, CONTRACT_HARDENING, 'rdp-shading.patch'),
        ):
            with self.subTest(name=name):
                self.check_guards(current, previous, name)

    def check_guards(self, current, previous, name):
        with TemporaryDirectory() as tmp:
            tree = materialize(Path(tmp), current)
            with self.assertRaisesRegex(ValueError, 'unexpected Repeat input'):
                change_version(tree, current, WAVE9)
            (Path(tmp) / name).write_bytes((HERE / name).read_bytes() + b'\n')
            with patch('prove_repeat_lw.HERE', Path(tmp)):
                with self.assertRaisesRegex(ValueError, 'overlay changed'):
                    change_version(tree, current, previous)
            self.assertEqual(tree_digest(tree), current)
            source = tree / 'n64/src/rdp_ops.rt'
            source.write_bytes(source.read_bytes() + b'\n')
            with self.assertRaisesRegex(ValueError, 'unexpected Repeat input'):
                change_version(tree, current, previous)

    def test_release(self):
        self.assertEqual(tree_digest(ROOT / 'crates'), FLASHRAM_VIBANK)
        matrix = json.loads((HERE / 'repeat-matrix.json').read_bytes())
        self.assertEqual(matrix['jobs'], 336)
        self.assertEqual(matrix['passed'], 336)
        self.assertEqual(matrix['changes'], {})
        self.assertEqual(len(set(matrix['runners'])), 2)
        for digest in matrix['runners']:
            self.assertRegex(digest, r'^[a-f0-9]{64}$')
