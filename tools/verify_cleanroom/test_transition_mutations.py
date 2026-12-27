import tempfile
import unittest
from pathlib import Path
import shutil

from transition_mutations import CASES, ROOT, mutate, vi_refusal


class TransitionMutationTests(unittest.TestCase):
    def test_unique_mutation_sites(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp)/'crates'
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns('target'))
            for case in CASES:
                mutate(copy, case)
                with self.assertRaises(ValueError):
                    mutate(copy, case)

    def test_explicit_vi_goals(self):
        proof = (ROOT/'rcp_dma/proofs/Lib.antt').read_text().splitlines()
        text = ''
        for clause in (4, 5):
            n = proof.index(f'vi-vi_advance_line-returns-clause-unnamed-{clause} known =') + 2
            text += (f'error: `grind` found no proof.\n  --> proofs/Lib.antt:{n}:5\n'
                     f'{proof[n-1]}\nthe goal fails, where it asks for\n')
        text += 'error: the theorem of `rattlen64_rcp_dma` failed, so nothing is proved'
        self.assertTrue(vi_refusal(text))
        for invalid in (text.replace('Lib.antt', 'Other.antt'), text.replace('grind', 'timeout'),
                        text.replace('rcp_dma', 'n64'), text+'\nerror: parsing failed'):
            self.assertFalse(vi_refusal(invalid))
