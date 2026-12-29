"""Check invalid victims on LW and SW."""
import hashlib
import json
from subprocess import CompletedProcess
import unittest

import run_clean_miss as lw
import run_invalid as invalid


class InvalidTests(unittest.TestCase):
    def test_single_mutation(self):
        edits = set()
        for name, (file, old, new, expected) in invalid.FAULTS.items():
            with self.subTest(name=name):
                self.assertEqual(len(expected), 8)
                self.assertTrue(any(expected))
                for fields in expected:
                    self.assertLessEqual(set(fields.split()), set(invalid.FIELDS[1:]))
                src = (lw.ROOT / 'crates' / file).read_text()
                edits.add((file, lw.mutate(src, old, new)))
                with self.assertRaises(ValueError):
                    lw.mutate(src + src, old, new)
        self.assertEqual(len(edits), len(invalid.FAULTS))

    def test_strict_rows(self):
        report = json.loads((lw.HERE / 'invalid-results.json').read_text())
        self.assertEqual(report['witness_sha256'], hashlib.sha256((lw.HERE / 'invalid.rt').read_bytes()).hexdigest())
        self.assertEqual([r['case'] for r in report['cases']], ['baseline', *invalid.FAULTS])
        for row in report['cases']:
            name, rows = row['case'], row['output']
            text = '\n'.join(rows) + '\n'
            expected = [] if name == 'baseline' else invalid.FAULTS[name][-1]
            with self.subTest(case=name):
                self.assertEqual(invalid.check_invalid(CompletedProcess([], 0, text), expected), rows)
                with self.assertRaises(RuntimeError):
                    invalid.check_invalid(CompletedProcess([], 1, text, 'failed'), expected)
                for bad in (text + text, text.replace('pre true', 'pre false'), '\n'.join(rows[1:]),
                            text.replace('invalid 3', 'invalid 2'), text.replace('memory', 'counters')):
                    with self.assertRaises(ValueError):
                        invalid.check_invalid(CompletedProcess([], 0, bad), expected)
                if expected:
                    with self.assertRaises(ValueError):
                        invalid.check_invalid(CompletedProcess([], 0, text), [])
