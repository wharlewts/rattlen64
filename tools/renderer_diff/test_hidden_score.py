"""Regression controls for the independent RDP memory and DP protocol checks."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import hidden_score as score
import seeded


class HiddenScoreTest(unittest.TestCase):
    def test_chunks(self):
        self.assertEqual(score.submission(bytes(4080) + seeded.SYNC)['chunks'], [])
        self.assertEqual(score.submission(bytes(4088) + seeded.SYNC)['chunks'], [[4096, 4096, 1]])
        tri = bytes([0x0f]) + bytes(175)
        stream = bytes(4088) + tri + seeded.SYNC
        good = b'CHUNK 4088 4088 0\nCHUNK 4272 4272 1\nDP 4272 4272 1\nRDP_REFERENCE_REPLAY_OK\n'
        expected = [[4088, 4088, 0], [4272, 4272, 1]]
        self.assertEqual(score.check_report(stream, good)['chunks'], expected)
        for invalid in (good.split(b'\n', 1)[1], good.replace(b'4088', b'4096'),
                        good.replace(b'4088 0', b'4088 1'), good + good):
            with self.assertRaises(ValueError):
                score.check_report(stream, invalid)
        for malformed in (b'', bytes(8), bytes(9), seeded.SYNC * 2, seeded.SYNC + tri[:8]):
            with self.assertRaises(ValueError):
                score.submission(malformed)

    def test_hidden_fault(self):
        zeros = {k: bytes(score.oracle.SIZES[k]) for k in score.KINDS}
        self.assertEqual(score.compare(zeros, zeros)['status'], 'exact')
        actual = dict(zeros, hidden=b'\x02' + zeros['hidden'][1:])
        result = score.compare(zeros, actual)
        self.assertEqual(result['status'], 'different')
        self.assertEqual(result['memory']['hidden']['different_bits'], 1)
        self.assertEqual(result['memory']['hidden']['different_bytes'], 1)
        self.assertEqual(result['memory']['rdram']['different_bytes'], 0)
        self.assertEqual(result['memory']['tmem']['different_bytes'], 0)
        for bad in (b'\x04' + zeros['hidden'][1:], zeros['hidden'][1:]):
            with self.assertRaises(ValueError):
                score.compare(zeros, dict(zeros, hidden=bad))

    def test_missing(self):
        manifest = score.oracle.load_manifest()
        with TemporaryDirectory() as tmp:
            rows = [score.measure(None, Path(tmp), n, h) for n, h in manifest['inputs'].items()]
        checks = dict(status='failed')
        result = score.totals(rows, checks)
        self.assertEqual(result['gate'], 'open')
        self.assertEqual(result['expanded']['status'], {'blocked_oracle': 72})
        self.assertEqual(result['status'], {'blocked_oracle': 445})
        for invalid in (rows[1:], rows[:-1] + rows[:1], [dict(rows[0], family='copy')] + rows[1:]):
            with self.assertRaises(ValueError):
                score.totals(invalid, checks)

    def test_receipt_drift(self):
        with TemporaryDirectory() as tmp:
            runner = Path(tmp) / 'runner'
            runner.write_bytes(b'example')
            root = score.verify_seeded.ROOT
            core = score.verify_seeded.tree_digest(root / 'crates')
            binary = score.digest(runner.read_bytes())
            identity = score.identity(root, runner, core, binary)
            for c, b in [(core, '0' * 64), ('0' * 64, binary)]:
                with self.assertRaises(ValueError):
                    score.identity(root, runner, c, b)
            altered = deepcopy(identity)
            altered['replay']['src/main.rt'] = '0' * 64
            with self.assertRaises(ValueError):
                score.verify_seeded.compare(altered, identity)

    def test_failed_controls_stop_before_draws(self):
        from unittest.mock import patch
        with (patch.object(score, 'identity', return_value={}),
              patch.object(score, 'controls', side_effect=ValueError('hidden sync identity failed')),
              patch.object(score, 'measure', side_effect=AssertionError('draw attempted'))):
            result = score.replay(None, None, None, None, None)
        self.assertEqual(result['controls']['cause'], 'hidden sync identity failed')
        self.assertEqual(result['totals']['status'], {'blocked_control': 445})
        self.assertEqual(result['totals']['gate'], 'open')

    def test_cli_check_before_publication(self):
        from unittest.mock import patch
        import sys
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'report'
            prior = Path(tmp) / 'prior'
            prior.write_text('{"totals":{"gate":"open"}}')
            argv = ['score', 'runner', 'cases', str(path), '--core-sha256', 'a',
                    '--runner-sha256', 'b', '--check']
            result = {'totals': {'gate': 'passed'}}
            for check in (path, prior):
                with (self.subTest(check=check), patch.object(sys, 'argv', argv + [str(check)]),
                      patch.object(score, 'replay', return_value=result)):
                    with self.assertRaises((OSError, ValueError, SystemExit)):
                        score.main()
                    self.assertFalse(path.exists())
