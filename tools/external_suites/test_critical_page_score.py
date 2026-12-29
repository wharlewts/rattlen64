"""Synthetic reduced rows for the prime-address sweep. No hardware evidence."""
import csv
from io import StringIO
import unittest

import critical_page_score as score
from critical_phase_score import HEADER


def rows(thresholds=(15, 18)):
    result = {}
    for name, rom in score.inventory().items():
        layout = score.LAYOUTS[name]
        for repeat in ('1', '2', '3'):
            row = dict(layout=name, repeat=repeat, rom_sha256=rom['rom_sha256'], digest='a'*64)
            for visit, threshold, delta in zip((2011, 2015), thresholds, (0, 5000)):
                bit = layout.bit
                if bit is None:
                    total = 18432
                elif bit in (20, 22):
                    total = 80000 + delta
                else:
                    total = (90000 if bit < threshold else 110000) + delta
                row.update({f'sum_{visit}': total + 2048*layout.pad, f'ones_{visit}': 2048,
                            f'marker_{visit}': 0, f'data_{visit}': 0})
            result[name, repeat] = row
    return result


def report(data, calibration=False):
    stream = StringIO()
    writer = csv.DictWriter(stream, HEADER)
    writer.writeheader()
    for row in data:
        writer.writerow({k: f'{v:08x}' if isinstance(v, int) else v for k, v in row.items()})
    stream.seek(0)
    return score.report(stream, calibration)


class PageScore(unittest.TestCase):
    def test_membership(self):
        data = rows()
        early = [row for (name, _), row in data.items() if name.startswith('cg-a')]
        self.assertEqual(len(early), 60)
        self.assertEqual(len(data), 120)
        extra = data['cg-b8-x22', '1']
        for subset, calibration in [(early + [extra], True), (early, False),
                                    (early[:-1], True), (early + early[:1], True),
                                    ([dict(early[0], rom_sha256=extra['rom_sha256']), *early[1:]], True)]:
            with self.assertRaises(ValueError):
                report(subset, calibration)

    def test_held_and_padding_cannot_fit(self):
        data = rows()
        early = report([row for (name, _), row in data.items() if name.startswith('cg-a')], True)
        self.assertEqual(early['trials'], 60)
        for (name, _), row in data.items():
            if name.startswith('cg-b') and '-x' in name:
                row['sum_2011'] = 300000
                row['sum_2015'] = 60000
        full = report(data.values())
        self.assertEqual(full['trials'], 120)
        for visit in (2011, 2015):
            before, after = early['visits'][visit], full['visits'][visit]
            self.assertEqual(before['scores'], {})
            self.assertEqual(before['predictions'], after['predictions'])
            self.assertEqual(after['scores']['page']['misses'], 54)
            self.assertEqual(after['predictions']['page']['loss'], 0)
            self.assertEqual(after['controls']['errors'], [])

    def test_cutoffs_and_bank_baseline(self):
        for threshold in range(14, 20):
            data = rows((threshold, threshold))
            result = score.predictions(data, 2011, score.plan())
            self.assertEqual(result['page'], dict(threshold=threshold, loss=0,
                                                  centers=dict(near=90000, same=110000, split=80000)))
            self.assertEqual(result['bank']['centers']['same'], 90000 if threshold >= 17 else 110000)
            self.assertEqual(result['bank']['loss'], 120000 * min(threshold-13, 20-threshold))
            self.assertEqual(len(result['held']), 20)
            for off in (0, 8):
                model = result['held']
                self.assertEqual(model[f'cg-b{off}-x{threshold-1}']['page'], 90000)
                self.assertEqual(model[f'cg-b{off}-x{threshold}']['page'], 110000)
                for bit in (20, 22):
                    self.assertEqual(model[f'cg-b{off}-x{bit}'], dict(bank=80000, page=80000))

    def test_flat_same_bank(self):
        data = rows((13, 13))
        fit = score.predictions(data, 2011, score.plan())
        self.assertEqual(fit['page']['loss'], fit['bank']['loss'])
        self.assertTrue(all(p['page'] == p['bank'] for p in fit['held'].values()))

    def test_signed_band_and_visit_separation(self):
        data = rows()
        for n, delta in enumerate((-1025, 1024, -1024), 1):
            data['cg-b8-x22', str(n)]['sum_2011'] += delta
        for (name, _), row in data.items():
            if name.startswith('cg-b') and '-x' in name:
                row['sum_2015'] += 11
        visits = report(reversed(list(data.values())))['visits']
        self.assertEqual(set(visits), {2011, 2015})
        for visit, threshold, missed, middle, maximum in [(2011, 15, 1, 0, 1025), (2015, 18, 0, 11, 11)]:
            entry = visits[visit]
            self.assertEqual(entry['predictions']['page']['threshold'], threshold)
            self.assertEqual(entry['controls']['errors'], [])
            page = entry['scores']['page']
            self.assertEqual((page['conflicts'], page['misses'], page['median'], page['maximum']),
                             (54, missed, middle, maximum))
            self.assertEqual(page['residuals']['cg-b0-hot'], [0, 0, 0])
        self.assertEqual(visits[2011]['scores']['page']['residuals']['cg-b8-x22'], [-1025, 1024, -1024])
        self.assertEqual(visits[2015]['scores']['bank']['residuals']['cg-b8-x18'], [20011]*3)

    def test_failed_controls_by_visit(self):
        data = rows()
        for name, field, bad, reason in [
                ('cg-a8-hot', 'sum', 18433, 'hot'), ('cg-a0-pad', 'sum', 20479, 'hot'),
                ('cg-b8-x22', 'marker', 1, 'measurement'), ('cg-a0-x14', 'data', 1, 'measurement'),
                ('cg-a8-x20', 'ones', 2049, 'measurement'), ('cg-b0-x13', 'sum', 51199, 'excess'),
                ('cg-b8-x19', 'sum', 411649, 'excess')]:
            with self.subTest(name=name):
                row = data[name, '2']
                old = row[field + '_2015']
                row[field + '_2015'] = bad
                visits = report(data.values())['visits']
                self.assertEqual(visits[2011]['controls']['errors'], [])
                self.assertIn([name, '2', reason], visits[2015]['controls']['errors'])
                row[field + '_2015'] = old

    def test_padding_extrema(self):
        data = rows()
        for gain in (1023, 1024, 3072, 3073):
            data['cg-a0-x13pad', '3']['sum_2011'] = 90000 + gain
            controls = score.controls(data, 2011, score.plan())
            interval = min(gain, 2048), max(gain, 2048)
            self.assertEqual(tuple(controls['padding']['x13pad']), interval)
            self.assertEqual(bool(controls['errors']), gain in (1023, 3073))

    def test_calibration_outlier_and_visit_format(self):
        data = rows()
        data['cg-a8-x20', '2']['sum_2011'] += 15001
        fit = score.predictions(data, 2011, score.plan())
        self.assertEqual(fit['page']['loss'], 15001)
        self.assertEqual(fit['held']['cg-b8-x22'], dict(bank=80000, page=80000))
        self.assertEqual(score.predictions(data, 2015, score.plan())['page']['loss'], 0)
        for key in ('sum_2011', 'marker_2015', 'ones_2011', 'data_2015'):
            bad = dict(data['cg-a8-x20', '2'])
            del bad[key]
            malformed = dict(data)
            malformed['cg-a8-x20', '2'] = bad
            with self.assertRaisesRegex(ValueError, 'word format'):
                report(malformed.values())
