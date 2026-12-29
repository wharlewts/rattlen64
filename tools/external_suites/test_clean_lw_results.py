"""Reproduce the reported warm decisions using only the six published CSVs."""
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
