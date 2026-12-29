"""Check the four clean SW witness offsets and their mutation diagnostics."""
import hashlib
import json
from subprocess import CompletedProcess
import unittest
from unittest.mock import patch

import run_clean_miss as lw
import run_clean_store as sw


class StoreTests(unittest.TestCase):
    def test_single_mutation(self):
        seen = set()
        for name, (file, old, new, expected) in sw.FAULTS.items():
            with self.subTest(name=name):
                self.assertTrue(expected and set(expected) <= set(sw.FIELDS[1:]))
                src = (lw.ROOT / 'crates' / file).read_text()
                seen.add((file, lw.mutate(src, old, new)))
                with self.assertRaises(ValueError):
                    lw.mutate(src + src, old, new)
        self.assertEqual(len(seen), len(sw.FAULTS))

    def test_requires_baseline(self):
        with patch.object(lw, 'run', side_effect=ValueError('bad baseline')) as run:
            with self.assertRaisesRegex(ValueError, 'bad baseline'):
                sw.campaign('clean_store.rt', sw.FAULTS, sw.check_store)
        self.assertEqual([call.args[1:3] for call in run.call_args_list], [('baseline', 'clean_store.rt')])

    def test_raw_results(self):
        report = json.loads((lw.HERE / 'clean-store-results.json').read_text())
        digest = hashlib.sha256((lw.HERE / 'clean_store.rt').read_bytes()).hexdigest()
        self.assertEqual(report['witness_sha256'], digest)
        self.assertEqual([row['case'] for row in report['cases']], ['baseline', *sw.FAULTS])
        for case in report['cases']:
            name, rows = case['case'], case['output']
            expected = [] if name == 'baseline' else sw.FAULTS[name][-1]
            text = '\n'.join(rows) + '\n'
            with self.subTest(name=name):
                self.assertEqual(sw.check_store(CompletedProcess([], 0, text), expected), rows)
                for bad in (text + rows[0], '\n'.join(rows[1:]), text.replace('pre true', 'pre false'),
                            text.replace('sw 12 ', 'sw 0 '), text.replace('mask', 'regs')):
                    with self.assertRaises(ValueError):
                        sw.check_store(CompletedProcess([], 0, bad), expected)
                with self.assertRaises(RuntimeError):
                    sw.check_store(CompletedProcess([], 1, text, 'failed'), expected)
                if expected:
                    with self.assertRaises(ValueError):
                        sw.check_store(CompletedProcess([], 0, text), [])
