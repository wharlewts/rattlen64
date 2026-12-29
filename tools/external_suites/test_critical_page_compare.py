"""Synthetic, deterministic tests. No captured values are used."""
import csv
import io
import json
import unittest

import critical_page_compare as compare
from critical_phase_score import HEADER


def observations(calibration=False, corrupt=False):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(HEADER)
    for (name, repeat), image in reversed(list(compare.trials(calibration).items())):
        x = compare.LAYOUTS[name]
        words = []
        for i in range(2):
            total = 18432 + 2048*x.pad
            if x.conflict:
                total += 80000 + 1000*i + (int(repeat)-2)*(512 if x.kind == 'a' else 1024)
            bad = corrupt and name == 'cg-b8-hot' and repeat == '2' and i == 1
            words.extend([total+int(bad), 100+i, 3 if bad else 0, 9 if bad else 0])
        writer.writerow([name, image, repeat, 'a'*64, *(f'{v:08x}' for v in words)])
    out.seek(0)
    return out


def replay():
    for name, x in compare.LAYOUTS.items():
        samples = []
        for j in range(2):
            for i in range(2):
                total = 18432 + x.pad*2048 + (80000 + j*10 if x.conflict else 0)
                samples.append([total, 500+i, 0, 0])
        yield dict(layout=name, samples=samples, runner_sha256='b'*64, pipeline=True,
                   observer_differences=[[2011, 0], [2015, 0]] if x.conflict else [])


def stream(records):
    return io.StringIO(''.join(json.dumps(r)+'\n' for r in records))


class PageComparison(unittest.TestCase):
    def test_signed_repeat_errors(self):
        result = compare.report(observations(), stream(replay()), runner='b'*64)
        self.assertEqual((result['trials'], len(result['rows'])), (120, 480))
        visit = result['visits'][2011]
        self.assertFalse(visit['controls']['errors'])
        scores = visit['profiles']['next_order']['held']['conflicts']
        self.assertEqual(scores, dict(count=54, maximum=1024, median=1024, misses=0))
        scores = visit['profiles']['next_order-silent']['held']['excess']
        self.assertEqual(scores, dict(count=54, maximum=1034, median=1014, misses=18))
        row = result['rows'][-1]
        self.assertEqual((row['layout'], row['hot']), ('cg-a0-x13pad', 'cg-a0-pad'))
        self.assertEqual((row['hardware_excess'], row['pipeline_excess']), (81512, 80010))
        self.assertEqual((row['residual'], row['excess_residual']), (1502, 1502))
        self.assertEqual((row['hardware_ones'], row['pipeline_ones']), (101, 501))

    def test_retain_failed_controls_and_subtract_matching_hot(self):
        r = compare.report(observations(corrupt=True), stream(replay()))
        self.assertFalse(r['visits'][2011]['controls']['errors'])
        self.assertTrue(r['visits'][2015]['controls']['errors'])
        rows = {x['layout']: x for x in r['rows'] if x['visit'] == 2015 and
                x['repeat'] == '2' and x['profile'] == 'next_order'}
        self.assertEqual(rows['cg-b8-hot']['hardware_marker'], 3)
        self.assertEqual(rows['cg-b8-hot']['hardware_data'], 9)
        self.assertEqual(rows['cg-b8-x22']['excess_residual'], 999)
        self.assertEqual(rows['cg-b0-x22']['excess_residual'], 1000)

    def test_calibration(self):
        subset = [r for r in replay() if compare.LAYOUTS[r['layout']].group != 'held']
        for inputs in [subset, replay()]:
            result = compare.report(observations(True), stream(inputs), True)
            self.assertEqual(len(result['rows']), 240)
            self.assertNotIn('held', result['visits'][2011]['profiles']['next_order'])
        with self.assertRaises(ValueError):
            compare.report(observations(), stream(subset), True)

    def test_bad_replay(self):
        records = list(replay())
        names = set(compare.LAYOUTS)
        for invalid in (records[:-1], records+records[:1], records[1:]):
            with self.assertRaises(ValueError):
                compare.pipeline_rows(stream(invalid), names)
        for change in (dict(layout='unknown'), dict(pipeline=False), dict(runner_sha256='a'*64),
                       dict(samples=[[1, 2049, 0, 0]]*4), dict(samples=[[1, 0, 1, 0]]*4),
                       dict(samples=[[True, 1, 0, 0]]*4), dict(samples=[]),
                       dict(observer_differences=[[2011, 0]])):
            with self.assertRaises(ValueError):
                compare.pipeline_rows(stream([dict(records[0], **change)]+records[1:]), names)
        with self.assertRaises(ValueError):
            compare.pipeline_rows(stream(records), names, 'a'*64)
