"""Verify dirty LW diagnostics distinguish an absent write from a lost one."""
import hashlib
import json
from subprocess import CompletedProcess
import unittest

import run_clean_miss as lw
import run_dirty_load as dirty


class DirtyLoadTests(unittest.TestCase):
    def test_unique_edits(self):
        edits = set()
        for name, (file, old, new, expected) in dirty.FAULTS.items():
            with self.subTest(name=name):
                self.assertEqual(len(expected), 6)
                self.assertTrue(any(expected))
                for fields in expected:
                    self.assertLessEqual(set(fields.split()), set(dirty.FIELDS[1:]))
                source = (lw.ROOT / 'crates' / file).read_text()
                edits.add((file, lw.mutate(source, old, new)))
                with self.assertRaises(ValueError):
                    lw.mutate(source + source, old, new)
        self.assertEqual(len(edits), len(dirty.FAULTS))

    def test_strict_results(self):
        report = json.loads((lw.HERE / 'dirty-load-results.json').read_text())
        self.assertEqual(report['witness_sha256'], hashlib.sha256((lw.HERE / 'dirty_load.rt').read_bytes()).hexdigest())
        self.assertEqual([r['case'] for r in report['cases']], ['baseline', *dirty.FAULTS])
        for row in report['cases']:
            name, rows = row['case'], row['output']
            text = '\n'.join(rows) + '\n'
            expected = [] if name == 'baseline' else dirty.FAULTS[name][-1]
            with self.subTest(case=name):
                self.assertEqual(dirty.check_dirty(CompletedProcess([], 0, text), expected), rows)
                with self.assertRaises(RuntimeError):
                    dirty.check_dirty(CompletedProcess([], 1, text, 'failed'), expected)
                for bad in (text + text, text.replace('pre true', 'pre false'), '\n'.join(rows[1:]),
                            text.replace('lw 3', 'lw 2'), text.replace('memory', 'counters')):
                    with self.assertRaises(ValueError):
                        dirty.check_dirty(CompletedProcess([], 0, bad), expected)
                if expected:
                    with self.assertRaises(ValueError):
                        dirty.check_dirty(CompletedProcess([], 0, text), [])

    def test_writeback_bounds(self):
        self.assertEqual(dirty.BAD_COPY[0], 'memory')
        self.assertEqual(dirty.BAD_COPY[1], 'regs bytes memory')
        self.assertEqual(dirty.BAD_COPY[2], 'memory')
        self.assertEqual(dirty.BAD_COPY[3], '')
        self.assertEqual(dirty.BAD_COPY[4], 'memory')
        self.assertEqual(dirty.BAD_COPY[5], '')
