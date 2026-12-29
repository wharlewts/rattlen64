import json
import unittest
from run_mutants import ROOT, locate


class Sites(unittest.TestCase):
    def test_frozen_bugs(self):
        for name in ['lw-sw', 'fetch']:
            path = ROOT / 'tools/proof_mutation' / (name + '-mutants.json')
            for bug in json.loads(path.read_text())['mutants']:
                source = (ROOT / 'crates' / bug['file']).read_text()
                at = locate(source, bug)
                self.assertEqual(locate('\n' * 200 + source, bug), at + 200)
                self.assertEqual(source.splitlines(True)[at], bug['before'])

    def test_lw_and_ll(self):
        bug = dict(function='exec_aligned_load', before='    write();\n', id='test', line=6)
        source = 'fn exec_aligned_load() {\n0x23 => {\n    write();\n}\n0x30 => {\n    write();\n}\n}\n'
        self.assertEqual(locate(source, bug), 2)
        with self.assertRaises(ValueError):
            locate(source.replace('0x23', '0x22'), bug)
        with self.assertRaises(ValueError):
            locate(source.replace('    write();', '    write();\n    write();'), bug)
