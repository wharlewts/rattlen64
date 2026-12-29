"""Validate control sites and replay every recorded diagnostic, including omissions."""
import hashlib
import json
from subprocess import CompletedProcess
import unittest

import run_cached as cached
import run_clean_miss as lw


def diagnostics(expected):
    lines = []
    for op in range(3):
        for path in range(4):
            for fill in ('false', 'true'):
                bad = expected[len(lines)].split() if expected else []
                fields = ' '.join(f'{key} {str(key not in bad).lower()}' for key in cached.FIELDS)
                lines.append(f'{op} {fill} {path} {fields}')
    return '\n'.join(lines) + '\n'


class CachedTests(unittest.TestCase):
    def test_sites(self):
        edits = set()
        for name, (file, old, new, expected) in cached.FAULTS.items():
            with self.subTest(name=name):
                self.assertEqual(len(expected), 24)
                self.assertTrue(any(expected))
                for fields in expected:
                    self.assertLessEqual(set(fields.split()), set(cached.FIELDS[1:]))
                source = (lw.ROOT / 'crates' / file).read_text()
                edits.add((file, lw.mutate(source, old, new)))
                with self.assertRaises(ValueError):
                    lw.mutate(source + source, old, new)
        self.assertEqual(len(edits), len(cached.FAULTS))

    def test_replay(self):
        report = json.loads((lw.HERE / 'cached-results.json').read_text())
        sha = hashlib.sha256((lw.HERE / 'cached.rt').read_bytes()).hexdigest()
        self.assertEqual(report['witness_sha256'], sha)
        self.assertEqual([r['case'] for r in report['cases']], ['baseline', *cached.FAULTS])
        for row in report['cases']:
            name = row['case']
            expected = [] if name == 'baseline' else cached.FAULTS[name][-1]
            with self.subTest(name=name):
                result = CompletedProcess([], 0, diagnostics(expected))
                self.assertEqual(cached.check_cached(result, expected), row['output'])
                if expected:
                    with self.assertRaises(ValueError):
                        cached.check_cached(result, [])

    def test_fail_closed(self):
        text = diagnostics([])
        with self.assertRaises(RuntimeError):
            cached.check_cached(CompletedProcess([], 1, text, 'failed'), [])
        for bad in (text + text, text.split('\n', 1)[1], text.replace('pre true', 'pre false'),
                    text.replace('0 false 1', '0 false 0'), text.replace('wb true', 'memory true')):
            with self.assertRaises(ValueError):
                cached.check_cached(CompletedProcess([], 0, bad), [])

    def test_coverage(self):
        for n, (op, fetch, path) in enumerate(cached.ROWS):
            with self.subTest(op=op, fetch=fetch, path=path):
                fetch_fault = 'bypass-hit' if fetch == 'hit' else 'decode-old-line'
                op_fault = {'lw': 'zero-extend', 'sw': 'missing-sw', 'zero': 'skip-zero'}[op]
                path_fault = {'clean': 'evict-clean', 'invalid': 'evict-invalid',
                              'dirty': 'skip-writeback', 'alias': 'refill-before-wb'}[path]
                for name in (fetch_fault, op_fault, path_fault):
                    self.assertTrue(cached.FAULTS[name][-1][n])
