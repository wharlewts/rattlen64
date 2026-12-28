from pathlib import Path
import tempfile
import unittest

import coverage_inventory as c


class Coverage(unittest.TestCase):
    def test_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            digest = c.stage(c.ROOT, out)
            self.assertEqual(c.tree_digest(c.ROOT / 'crates'), digest)
            folder = out / 'crates/n64'
            text = (folder / 'maraca.toml').read_text()
            self.assertEqual(text.count('[dependencies]'), 1)
            for dep, sibling in c.dependencies(folder).items():
                self.assertIn(f'{dep} = {{ path = "{sibling}" }}', text)

    def test_names(self):
        dep = dict(name='sample', pub_fns=['first', 'second', 'first'],
                   contract_fns=['first', 'private'],
                   called_fns=[dict(fn_name='first', dep_name='sample',
                                    functionally_verified=ok) for ok in [True, False]])
        audit = dict(seed_name='rattlen64_n64', policy_level='strict', dependencies=[dep])
        result = c.count(dict(policy_audit=audit), 'strict', ['sample'])
        self.assertEqual(result['sample'], dict(public=2, covered=1, called=1,
                                               called_covered=0, gaps=['second']))
        for invalid in [[], [dep, dep], [dict(dep, name='other')]]:
            with self.assertRaises(ValueError):
                c.count(dict(policy_audit=dict(audit, dependencies=invalid)), 'strict', ['sample'])
