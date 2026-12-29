"""Controls for partial worker output and completed samples."""
import json
import unittest
from mutate import HERE, checked_results


class Results(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((HERE/'fetch-rerun-mutants.json').read_text())
        self.rows = (HERE/'pinned-release.jsonl').read_text().splitlines()

    def test_published(self):
        for stem in ['baseline', 'rerun', 'fetch', 'fetch-rerun', 'lw-sw']:
            plan = json.loads((HERE/f'{stem}-mutants.json').read_text())
            rows = (HERE/f'{stem}-results.jsonl').read_text().splitlines()
            self.assertEqual(len(checked_results(plan, rows)), len(plan['mutants'])+2)
        self.assertEqual(len(checked_results(self.plan, self.rows)), 112)

    def test_coverage(self):
        self.assertEqual(len(checked_results(self.plan, self.rows[:1], partial=True)), 1)
        with self.assertRaises(ValueError):
            checked_results(self.plan, self.rows[1:])
        with self.assertRaises(ValueError):
            checked_results(self.plan, self.rows[:2]*2, partial=True)
        with self.assertRaises(ValueError):
            checked_results(self.plan, ['{"id":"unexpected"}'], partial=True)
        with self.assertRaises(ValueError):
            checked_results(dict(mutants=self.plan['mutants']*2), [], partial=True)

    def test_outcome(self):
        row = next(r for r in map(json.loads, self.rows) if 'n64' in r)
        for bad in [dict(row, verdict='unknown'), dict(row, own=dict(rc=101, errors=[])),
                    {k:v for k,v in row.items() if k != 'n64'}]:
            with self.assertRaises(ValueError):
                checked_results(self.plan, [json.dumps(bad)], partial=True)
