"""Lock the paired signed-zero observations without importing any console artifacts."""
import csv
from pathlib import Path
import unittest

from division import IMAGES

DATA = Path(__file__).resolve().parents[2]/'docs/validation'


class Division(unittest.TestCase):
    def test_signed_division(self):
        with (DATA/'window57-paired.csv').open() as f:
            rows = list(csv.DictReader(f))
        with (DATA/'window57.csv').open() as f:
            baseline = list(csv.DictReader(f))
        self.assertEqual(len(rows), 72)
        names = ('inf_zero', 'one_zero', 'zero_zero', 'inf_inf', 'one_inf',
                 'inf_one', 'one_two', 'one_three', 'zero_one')
        expected = {(image, name+sign) for image in IMAGES for name in names
                    for sign in ('00', '01', '10', '11')}
        self.assertEqual({(r['image'], r['packet']) for r in rows}, expected)
        for row, old in zip(rows, baseline, strict=True):
            self.assertEqual({k: row[k] for k in old}, old)
            for key in ('hi', 'lo', 'fcsr'):
                actual = row['1_'+key]
                for mode in ('2', '3', 'new-default', 'new-pipeline'):
                    self.assertEqual(row[mode+'_'+key], actual)
                changed = key == 'fcsr' and row['packet'].startswith('inf_zero')
                if changed:
                    self.assertEqual(actual, '01000000')
                for mode in ('default', 'pipeline'):
                    self.assertEqual(row[mode+'_'+key], '01008020' if changed else actual)
