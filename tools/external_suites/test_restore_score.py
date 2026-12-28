import csv
from pathlib import Path
import unittest

from restore_score import report

DATA = Path(__file__).resolve().parents[2] / 'docs/validation/restore-observations.csv'


class RestoreScore(unittest.TestCase):
    def setUp(self):
        with DATA.open() as stream:
            self.rows = list(csv.DictReader(stream))
        self.groups = ['calibration', 'held', 'translated', 'rate', 'visibility', 'nested']

    def test_held(self):
        scores = report(self.rows, self.groups)
        self.assertEqual(scores['held']['sample'], dict(trials=12, misses=[], full_matches=0))
        self.assertEqual(len(scores['held']['original']['misses']), 6)
        self.assertFalse(scores['gap9_silent_drift'])
        self.assertEqual([r['dpc_delta'] for r in scores['rate']['nop60']], [160017, 160016, 160016])

    def test_invalid(self):
        for rows in [self.rows[:-1], self.rows + self.rows[:1],
                     [dict(self.rows[0], rom_sha256='1'*64)] + self.rows[1:]]:
            with self.assertRaises(ValueError):
                report(rows, self.groups)

    def test_projection(self):
        row = next(r for r in self.rows if r['layout'] == 'mid9')
        row['compare'] = '00000000'
        misses = report(self.rows, self.groups)['translated']['sample']['misses']
        self.assertEqual(misses, [['mid9', '1', ['compare']]])
