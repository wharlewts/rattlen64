"""Reproduce the reported warm decisions using only published observations."""
import unittest

import bank_chart
import critical_bank_score as bank
import critical_expansion_score as expansion
import critical_pair_score as paired
import critical_phase_score as phase
import critical_service as service
import critical_word_score as word
import restore_phase_score as restore


def observations(group):
    return (bank_chart.TABLES / f'{group}-observations.csv').open(newline='')


class PublishedTrials(unittest.TestCase):
    def test_count(self):
        with observations('restore-phase') as stream:
            groups = restore.report(restore.read(stream))
        for group, matches in [('calibration', 11), ('held', 12)]:
            self.assertEqual(groups[group]['trials'], 12)
            self.assertEqual(groups[group]['matches'], matches)

    def test_preserve_unresolved(self):
        for label, scorer, n, last in [
            ('word', word, 36, 'unresolved'),
            ('phase', phase, 60, 'neutral'),
            ('pair', paired, 36, 'unresolved'),
        ]:
            with observations('critical-'+label) as stream:
                result = scorer.report(stream)
            self.assertEqual(result['trials'], n)
            self.assertEqual(result['visits'][2011]['classification'], 'unresolved')
            self.assertEqual(result['visits'][2015]['classification'], last)
            self.assertEqual(result['classification'], 'unresolved')

    def test_paired_model(self):
        costs = {service.charges(i, 2048) for i in range(service.PERIOD)}
        self.assertEqual(costs, {54, 55, 56})
        with observations('critical-pair') as stream:
            result = service.compare_hardware(stream, costs)
        self.assertEqual(result['outside'], dict(hot=0, conflict=35))
        self.assertEqual(result['inside']['conflict'], [['cq-p8-miss', '3', 2015, 105760]])

    def test_bank_directions(self):
        with observations('critical-bank') as stream:
            first = bank.report(stream)
        self.assertEqual((first['trials'], first['classification']), (36, 'split_faster'))
        with observations('critical-expansion') as stream:
            second = expansion.report(stream)
        self.assertEqual((second['trials'], second['classification']), (24, 'faster'))
        self.assertEqual(second['remote_vs_split'], 'neutral')
        self.assertEqual(second['transfer'], dict(passed=33, total=36, classification='unresolved'))

    def test_chart(self):
        asset = bank_chart.ROOT / 'assets/clean-lw-bank-ranges.svg'
        self.assertEqual(asset.read_text(), bank_chart.chart())

    def test_held_bank_and_page(self):
        import json
        from critical_page_score import locked_report
        from critical_page import restore
        import page_chart
        tables = restore.TABLES
        with (tables/'critical-page-calibration.csv').open() as f:
            lock = locked_report(f, True)
        self.assertEqual(json.loads(json.dumps(lock)),
                         json.loads((tables/'critical-page-lock.json').read_text()))
        with observations('critical-page') as f:
            result = locked_report(f)
        self.assertEqual(result['trials'], 120)
        self.assertEqual(json.loads(json.dumps(result)),
                         json.loads((tables/'critical-page-score.json').read_text()))
        for case, misses in ((2011, 6), (2015, 4)):
            visit = result['visits'][case]
            self.assertTrue(visit['diagnostic_only'])
            self.assertEqual([err[-1] for err in visit['controls']['errors']], ['padding'])
            for model in ('bank', 'page'):
                self.assertEqual(visit['scores'][model]['misses'], misses)
                self.assertEqual(visit['scores'][model]['conflicts'], 54)
        self.assertEqual((page_chart.ROOT/'assets/clean-lw-held.svg').read_text(), page_chart.chart())

    def test_held_pipeline(self):
        import csv
        from critical_page import restore
        import critical_page_compare as compare
        with observations('critical-page') as f, (restore.TABLES/'critical-page-pipeline.jsonl').open() as g:
            result = compare.report(f, g, runner='6478c662263ca20b70180808b806ee7ff33676d22c3f025872d2e25a65c46353')
        self.assertEqual(len(result['rows']), 480)
        self.assertEqual(len(result['unresolved']), 18)
        with (restore.TABLES/'critical-page-residuals.csv').open() as f:
            self.assertEqual(list(csv.DictReader(f)),
                             [{k: str(v) for k, v in row.items()} for row in result['rows']])
        for case, misses in ((2011, 23), (2015, 18)):
            for summary in result['visits'][case]['profiles'].values():
                self.assertEqual(summary['held']['conflicts']['misses'], misses)

    def test_interleaved_padding(self):
        import critical_interleave_score as ci
        with observations('critical-interleave') as stream:
            result = ci.report(stream)
        self.assertEqual(result['trials'], 18)
        gains = []
        for visit in result['visits'].values():
            self.assertEqual(visit['classification'], 'within_bounds')
            for order in ('01', '10'):
                gains.extend(visit['deltas']['ci-x13-' + order])
        self.assertEqual((len(gains), min(gains), max(gains)), (12, 1933, 2108))

    def test_vi_mode(self):
        import critical_vi_score as vi
        with observations('critical-vi') as stream:
            result = vi.report(stream)
        self.assertEqual(result['trials'], 18)
        self.assertEqual(result['results'], dict(hot='inside_band', x13='active_slower', x20='unresolved'))
        for case, bounds in ((2011, [2263, 2419]), (2015, [2385, 2402])):
            visit = result['visits'][case]
            self.assertEqual(visit['errors'], [])
            self.assertEqual(visit['comparisons']['x13']['bounds'], bounds)
        self.assertEqual(result['visits'][2015]['comparisons']['x20']['differences'], [730, 459, -2146])
