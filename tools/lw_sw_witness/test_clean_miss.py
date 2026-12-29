"""Host tests for the independent clean LW miss runner and recorded output."""
import hashlib
import json
from subprocess import CompletedProcess
import unittest
from unittest.mock import patch

import run_clean_miss as lw


class CleanMissTests(unittest.TestCase):
    def test_unique_sites(self):
        edits = set()
        for name, (file, old, new, expected) in lw.FAULTS.items():
            with self.subTest(case=name):
                source = (lw.ROOT / 'crates' / file).read_text()
                self.assertTrue(expected and set(expected) <= set(lw.FIELDS[1:]))
                with self.assertRaises(ValueError):
                    lw.mutate(source + source, old, new)
                with self.assertRaises(ValueError):
                    lw.mutate('', old, new)
                edits.add((file, lw.mutate(source, old, new)))
        self.assertEqual(len(edits), len(lw.FAULTS))

    def test_requires_baseline(self):
        with patch.object(lw, 'run', side_effect=ValueError('bad baseline')) as run:
            with self.assertRaisesRegex(ValueError, 'bad baseline'):
                lw.campaign()
        self.assertEqual([call.args[1] for call in run.call_args_list], ['baseline'])

    def test_strict_results(self):
        report = json.loads((lw.HERE / 'clean-miss-results.json').read_text())
        digest = hashlib.sha256((lw.HERE / 'clean_miss.rt').read_bytes()).hexdigest()
        self.assertEqual(report['witness_sha256'], digest)
        self.assertEqual([row['case'] for row in report['cases']], ['baseline', *lw.FAULTS])
        for row in report['cases']:
            name = row['case']
            text = row['output'] + '\n'
            expected = [] if name == 'baseline' else lw.FAULTS[name][-1]
            with self.subTest(case=name):
                self.assertEqual(lw.check(CompletedProcess([], 0, text), expected), row['output'])
                with self.assertRaises(RuntimeError):
                    lw.check(CompletedProcess([], 1, text, 'failed'), expected)
                for bad in ('', text + text, text.replace('pre true', 'pre false'),
                            text.replace('word', 'sign'), text.split(' counters')[0]):
                    with self.assertRaises(ValueError):
                        lw.check(CompletedProcess([], 0, bad), expected)
                if expected:
                    with self.assertRaises(ValueError):
                        lw.check(CompletedProcess([], 0, text), [])
