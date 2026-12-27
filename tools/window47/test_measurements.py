"""Verify published DMA summaries and guard against dropping repeated observations."""
import csv
from pathlib import Path
import tempfile
import unittest

from score_holdout import score
from score_rotation import load, metrics

DATA = Path(__file__).resolve().parents[2]/'docs/validation'


class Measurements(unittest.TestCase):
    def test_holdout(self):
        values = list(score(DATA/'window54.csv'))
        self.assertEqual(values[-1], ('all', 'fifo-deferred', 144, 108, 2, 2, '7.493', 117))

    def test_rotation(self):
        rows = load(DATA/'window55.csv')
        results = {
            'fifo-off': (553, 0, '20.249'),
            'fifo-mmio': (553, 14, '9.804'),
            'fifo-deferred': (585, 47, '8.595'),
            'fifo-rows': (661, 27, '7.804'),
            'fifo-pages': (664, 42, '7.502'),
            'fifo-directional': (757, 49, '5.830'),
        }
        for model, (hits, joint, mae) in results.items():
            total, polls, _, pairs, error, ceiling, *_ = metrics(rows, model)
            self.assertEqual((total, polls, pairs, error, ceiling), (864, hits, joint, mae, 641))

    def test_incomplete_or_reordered_packets(self):
        with (DATA/'window55.csv').open() as stream:
            rows = list(csv.reader(stream))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'changed.csv'
            wrong = rows[1].copy()
            wrong[2] = rows[2][2]
            for altered in (rows[:-1], rows+[rows[1]], [rows[0], wrong, *rows[2:]]):
                with path.open('w') as stream:
                    csv.writer(stream).writerows(altered)
                with self.assertRaises(ValueError):
                    load(path)
