"""Check observer disagreements, controls and the calibration boundary."""
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import critical_page as page
import critical_page_score as score
import critical_page_compare as compare
from test_critical_page_compare import observations, replay, stream


class PageEvidence(unittest.TestCase):
    def test_lock(self):
        with TemporaryDirectory() as name, patch.object(page.restore, 'TABLES', Path(name)):
            # Keep the actual inventory and plan available in the isolated directory.
            for leaf in ('critical-page.csv', 'critical-page-plan.json'):
                source = Path(__file__).resolve().parents[2]/'docs'/'validation'/leaf
                (Path(name)/leaf).write_bytes(source.read_bytes())
            lock = score.locked_report(observations(True), True)
            target = Path(name)/'critical-page-lock.json'
            target.write_text(json.dumps(lock))
            self.assertEqual(score.locked_report(observations())['trials'], 120)
            original = observations().getvalue()
            with self.assertRaisesRegex(ValueError, 'calibration data changed'):
                score.locked_report(StringIO(original.replace('a'*64, 'b'*64)))
            lock['visits'][2011]['predictions']['held']['cg-b8-x22']['bank'] += 1
            target.write_text(json.dumps(lock))
            with self.assertRaisesRegex(ValueError, 'held predictions changed'):
                score.locked_report(observations())

    def test_observer_delta(self):
        a = [(0, 0)] * len(page.KEYS)
        for case in (2011, 2015):
            a[page.KEYS.index((case, 0))] = (103652, 1024)
        b = list(a)
        b[page.KEYS.index((2020, 0))] = (0, 30)
        layout = page.LAYOUTS['cg-b0-x13']
        with self.assertRaisesRegex(ValueError, 'unexpected observer'):
            page.inspect(layout, [a, b], True)
        row = page.diagnostic(layout, [a, b], True)
        self.assertEqual(row['unresolved'], [[(2020, 0), (0, 0), (0, 30)]])
        records = list(replay())
        next(x for x in records if x['layout'] == 'cg-b0-x13').update(row)
        result = compare.report(observations(), stream(records))
        self.assertEqual(result['unresolved'], {'cg-b0-x13': [[[2020, 0], [0, 0], [0, 30]]]})
        b[page.KEYS.index((2011, 1))] = (0, 1)
        with self.assertRaisesRegex(ValueError, 'error mask'):
            page.diagnostic(layout, [a, b], True)
