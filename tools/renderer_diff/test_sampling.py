"""Guard the exact R2 inventory, controls and the corrected texel reductions."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import sampling
from sampling_trace import project, relative
from verify_seeded import compare, ROOT


class SamplingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = json.loads((ROOT / 'docs/validation/expanded-sampling.json').read_text(),
                                 object_pairs_hook=sampling.unique_keys)
        cls.rows = cls.receipt['rows']
        cls.by_name = {r['case']: r for r in cls.rows}

    def test_inventory(self):
        frozen = sampling.load_manifest()['inputs']
        self.assertEqual(len(self.rows), 72)
        self.assertEqual(self.receipt['totals'], sampling.score(self.rows))
        self.assertEqual(self.receipt['totals']['sampling'], 56)
        self.assertEqual(self.receipt['totals']['combiner'], 0)
        self.assertEqual(len(self.receipt['controls']), 10)
        for row in self.rows:
            hashes = frozen[row['case']]
            self.assertEqual(row['expected_rdram_sha256'], hashes['rdram'])
            for key in ('baseline', 'candidate'):
                submission = row[key]
                self.assertEqual(submission['rdram_bytes'], 4 << 20)
                self.assertEqual(submission['tmem_bytes'], 4096)
                self.assertEqual(submission['tmem_sha256'], row['logical_tmem_sha256'])
                self.assertEqual(submission['current'], submission['end'])
                self.assertEqual(submission['sync_count'], 1)
                self.assertEqual(submission['rdram_sha256'] == hashes['rdram'],
                                 submission['different_bytes'] == 0)

    def test_missing(self):
        # Preserve each original identity even when the entire archive is absent.
        with tempfile.TemporaryDirectory() as root:
            report = sampling.panel((None, None), Path(root), sampling.load_manifest()['inputs'])
        self.assertEqual(report['totals']['blocked'], sorted(sampling.NAMES))
        self.assertEqual(report['totals']['sampling_gate'], 'open')
        self.assertNotIn(root, json.dumps(report))
        # Missing combiner measurements also make the inventory incomplete.
        rows = deepcopy(self.rows)
        self.assertTrue(rows[0]['case'].startswith('combiner'))
        rows[0]['status'] = 'blocked'
        self.assertEqual(sampling.score(rows)['sampling_gate'], 'open')

    def test_bad_agreement(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / 'tex-rect-1.log'
            for log in ('', '[INFO]: Running suite: tex-rect-i8\n====== PASSED ======',
                        '[INFO]: Running suite: tex-rect\n====== PASSED ======\n====== FAILED ======'):
                p.write_text(log)
                with self.assertRaisesRegex(ValueError, 'upstream agreement'):
                    sampling.read_case(Path(root), 'tex-rect-1', {})

    def test_drift(self):
        swapped = deepcopy(self.rows)
        swapped[0]['family'] = 'copy'
        for rows in (self.rows[:-1], self.rows[:-1]+self.rows[:1], swapped):
            with self.assertRaises(ValueError):
                sampling.score(rows)
        for parent, key, value in [('identity', 'crates_sha256', '0'*64),
                                   ('identity', 'runner_sha256', '0'*64), ('rows', 0, None)]:
            bad = deepcopy(self.receipt)
            bad[parent][key] = value
            with self.assertRaises(ValueError):
                compare(bad, self.receipt)

    def test_first_pixels(self):
        self.assertEqual(sum('reduction' in r for r in self.rows), 9)
        self.assertEqual(sum('last_coverage' in r for r in self.rows), 2)
        for name, before, after in [('tex-rect-i8-5', 'df', '7a'),
                                    ('interpolation-color-texture-rgba4-2', '739d', '6b5b'),
                                    ('texture-convert-1cycle-RGBAplain-1', 'fe21', '0fff')]:
            pair = self.by_name[name]['reduction']
            self.assertEqual(pair['baseline']['pixel'], before)
            self.assertEqual(pair['candidate']['pixel'], after)
        mask = self.by_name['interpolation-color-texture-rgba4-2']['last_coverage']
        self.assertEqual((mask['baseline']['coverage_mask'], mask['candidate']['coverage_mask']), (253, 17))

    def test_fractional_and_reciprocal_limits(self):
        self.assertEqual(relative(48, 0, 0, 7, False), 48)
        self.assertEqual(relative(56, 0, 0, 7, False), 32)
        self.assertEqual(project(16120, 19835, False), 26629)
        self.assertEqual(project(8192, 70 << 8, False), 14979)
        self.assertEqual(project(-1, 32767, False), -1)
        self.assertEqual(project(-32768, 0, False), 32767)
        self.assertEqual(project(-32768, 1, False), -32768)

    def test_flipped_mask(self):
        pair = self.by_name['tex-rect-i8-5']['reduction']
        for label in ('baseline', 'candidate'):
            self.assertEqual(pair[label]['coverage_mask'], 255)
        from sampling_trace import rectangle_mask
        # Fractional left and top, followed by a tighter scissor.
        self.assertEqual(rectangle_mask(0x2400400400001001, 0x2d00000000004004, 0, 0), 0xec)
        self.assertEqual(rectangle_mask(0x2500400400000000, 0x2d00000000001004, 0, 0), 0x11)

    def test_private_runner_error(self):
        from subprocess import CompletedProcess
        from unittest.mock import patch
        secret = b'/private/machine/path'
        reply = CompletedProcess([], 0, stdout=b'DP 8 8 1\n' + secret + b'\n')
        memory = bytes(4 << 20)
        capture = (sampling.seeded.SYNC, memory, bytes(4096), memory, '0'*64)
        with (patch('sampling.read_case', return_value=capture),
              patch('seeded.subprocess.run', return_value=reply)):
            report = sampling.panel(('runner', 'runner'), None, sampling.load_manifest()['inputs'])
        self.assertNotIn(secret.decode(), json.dumps(report))
        self.assertEqual({r['reason'] for r in report['rows']}, {'invalid_submission'})
        self.assertEqual(report['totals']['sampling_gate'], 'open')
