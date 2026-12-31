"""Reject negative controls without modifying the retained proof receipts."""

import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import check_strengthening as check


class Strengthening(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((check.BUNDLE / 'after.json').read_text())

    def test_receipts(self):
        self.assertEqual(check.check(), {'before': 22, 'after': 22, 'helpers': 12})

    def test_missing_and_changed_stream(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'experiment'
            shutil.copytree(check.BUNDLE, root)
            stream = root / 'after.jsonl'
            stream.unlink()
            with self.assertRaises(FileNotFoundError):
                check.check(root)
            stream.write_text('{}\n')
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                check.check(root)

    def test_wrong_site_and_repeated_id(self):
        sites = check.witnessed_sites()
        changed = copy.deepcopy(self.plan)
        changed['mutants'][0]['after'] = changed['mutants'][0]['before']
        with self.assertRaisesRegex(ValueError, 'differs'):
            check.check_plan(changed, sites)
        changed['mutants'][0] = changed['mutants'][1]
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            check.check_plan(changed, sites)

    def test_cache_context(self):
        site = next(m for m in self.plan['mutants'] if m['id'] == 'cache-E6')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / site['file']
            path.parent.mkdir(parents=True)
            path.write_text('fn cache_op_icache() {\n    if invalidate {\n    let line = first;\n'
                            + site['before'] + '    }\n    } else {\n    let line = other;\n'
                            + site['before'] + '    }\n    }\n}\n')
            self.assertNotEqual(check.context(root, dict(site, line=4)),
                                check.context(root, dict(site, line=8)))

    def test_source_binding_and_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'source digest mismatch'):
                check.check_source('after', root, self.plan, root, {})
        source = 'fn f(x: u32) -> u32\n{\n    x\n}\n'
        proof = '    ensures { result ≡ x }\n'
        self.assertEqual(check.executable(source.replace('\n{', '\n' + proof + '{')), source)
        self.assertNotEqual(check.executable(source.replace('\n{', '\n    requires { x < 3 }\n{')), source)
        self.assertNotEqual(check.executable(source.replace('    x', '    0')), source)

    def test_uncovered_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = Path(tmp) / 'before', Path(tmp) / 'after'
            file = 'bus/src/lib.rt'
            for d, value in [(before, '0'), (after, '1')]:
                (d / file).parent.mkdir(parents=True)
                (d / file).write_text('fn f() -> u32\n    ensures { result ≡ ' + value + ' }\n{\n    1\n}\n')
            edit = dict(file=file, function='f', id='fault', line=4)
            check.check_coverage(before, after, [edit])
            for edits in [[], [edit, edit], [dict(edit, line=2)]]:
                with self.assertRaisesRegex(ValueError, 'coverage differ'):
                    check.check_coverage(before, after, edits)

    def test_verdict_and_controls(self):
        lines = (check.BUNDLE / 'after.jsonl').read_text().splitlines()
        for changed in [lines[1:], lines + lines[:1]]:
            with self.assertRaises(ValueError):
                check.check_results(self.plan, changed, 'killed')
        with self.assertRaisesRegex(ValueError, 'expected survived'):
            check.check_results(self.plan, lines, 'survived')
