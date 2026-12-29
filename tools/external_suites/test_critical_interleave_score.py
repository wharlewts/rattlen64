"""Synthetic arms check signs, placebo, sticky masks, bounds and membership."""
import csv
from io import StringIO
import unittest

import critical_interleave_score as ci


def fixture():
    data = {}
    for key, image in ci.trials().items():
        layout = ci.LAYOUTS[key[0]]
        base = 102750 if layout.conflict else 18432
        a, b = [base + 2048 * pad for pad in layout.pads]
        data[key] = [key[0], image, key[1], 'a'*64, a, b, 0, 0, a, b, 0, 0]
    return data


def run(data):
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(ci.COLUMNS)
    for values in data.values():
        writer.writerow([*values[:4], *(f'{x:08x}' for x in values[4:])])
    stream.seek(0)
    return ci.report(stream)


class TestArms(unittest.TestCase):
    def test_directions(self):
        result = run(fixture())
        self.assertEqual(result['trials'], 18)
        for v in result['visits'].values():
            self.assertEqual(v['errors'], [])
            for k, values in v['deltas'].items():
                self.assertEqual(values, [0 if k.endswith('00') else 2048]*3)

    def test_endpoint(self):
        for layout in ('ci-x13-00', 'ci-x13-01', 'ci-x13-10'):
            for change in (-1025, -1024, 1024, 1025):
                rows = fixture()
                rows[layout, '1'][4] += change
                visits = run(rows)['visits']
                self.assertEqual(bool(visits[2011]['errors']), abs(change) > 1024)
                self.assertEqual(visits[2015]['errors'], [])

    def test_masks_and_intervals(self):
        for i in range(8, 12):
            rows = fixture()
            rows['ci-hot-10', '3'][i] += 1
            visits = run(rows)['visits']
            self.assertEqual(visits[2011]['errors'], [])
            self.assertEqual(visits[2015]['classification'], 'unresolved')

    def test_bad_rows(self):
        for i in (0, 1, 2, 3):
            rows = fixture()
            rows['ci-hot-00', '2'][i] = 'wrong'
            with self.assertRaises(ValueError):
                run(rows)
        rows = fixture()
        rows.popitem()
        with self.assertRaises(ValueError):
            run(rows)
