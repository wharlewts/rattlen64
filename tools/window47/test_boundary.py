import unittest
from pathlib import Path

import boundary
import cutoff
import experiment
import phase
import tiny

DATA = Path(__file__).resolve().parents[2]/'docs/validation'


class BoundaryTests(unittest.TestCase):
    def test_cancellation(self):
        rows = list(cutoff.report(DATA/'window64-cut.csv'))
        self.assertEqual(sum(row[2] for row in rows), 168)
        for image, exponent, missed, runs in rows:
            limit = 25 if image.endswith('s') else 57
            self.assertEqual(missed, runs if int(exponent[1:]) <= limit else 0)

    def test_product_prediction(self):
        rows = list(boundary.score(DATA/'window64.csv'))
        for name, mode, hits, total, misses in rows:
            if mode == 'prediction':
                self.assertEqual(hits, total, (name, misses))
        values = list(experiment.compare(DATA/'window64.csv', DATA/'window64-experiment.csv'))
        self.assertEqual(len(values), 4)
        for _, _, _, hits in values:
            self.assertEqual(hits, 108)

    def test_calibration(self):
        base = DATA/'window62.csv'
        scores = list(tiny.score(base))
        for mode in tiny.MODES[:2]:
            self.assertEqual(sum(row[5] for row in scores if row[1] == mode), 732)
        values = list(experiment.compare(base, DATA/'window62-experiment.csv'))
        self.assertEqual(len(values), 16)
        for name, _, before, after in values:
            self.assertEqual(after, 108 if 'mul' in name else before)

    def test_phase_targets(self):
        rows = list(phase.score(DATA/'window59.csv'))
        self.assertEqual(sum(row[-1] for row in rows), 52)
        self.assertIn(('a', 9, 9, 18, 4, 0, 0), rows)
        self.assertIn(('c', 9, 9, 18, 18, 0, 0), rows)
