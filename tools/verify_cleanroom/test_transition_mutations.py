import tempfile
import unittest
from pathlib import Path
import shutil

from transition_mutations import CASES, ROOT, bits_refusal, mutate, vi_refusal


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

    def test_arithmetic_obligations(self):
        proof = (ROOT/'bits/proofs/Lib.antt').read_text().splitlines()
        for control, field, lhs in (
                (56, 'known.if-r_fin-ne0', 'known.if-r_fin-ne0.sticky'),
                (57, 'known.sqrt_step55-r_fin.ensures.value.2', None),
                (58, 'known.num.is', 'known.num.result')):
            if control == 57:
                tactic = f'omega ({field})'
                error = ('error: `omega`: the goal does not follow from what it read. '
                         'All of that holds, and the goal fails, at '
                         '`known.sqrt_step55-r_fin.result.1 * known.sqrt_step55-r_fin.result.1`')
            else:
                tactic = f'grind only (default_tactic, {field})'
                error = ('error: check the values shown by hand:\n'
                         f'`grind` found no proof, the goal fails, where it asks for `{lhs} ≡ 0`')
            n = proof.index(f'        {tactic} in') + 1
            text = (f'{error}\n   --> proofs/Lib.antt:{n}:9\n{n} | {proof[n-1]}\n'
                    'error: the theorem of `rattlen64_bits` failed, so nothing is proved')
            if control == 58:
                self.assertFalse(bits_refusal(control, text))
                sig = next(i for i, s in enumerate(proof, 1) if s.startswith(
                    '        × 67108864 ≤ g × g < 134217728) = grind only'))
                extra = ('error: list a lemma about the terms that it did not look into\n'
                         f'   --> proofs/Lib.antt:{sig}:43\n{sig} | {proof[sig-1]}\n'
                         '`grind` found no proof. It did not look into ...\n'
                         'the goal fails, where it asks for `known.sig_grs.result ≡ 0`\n')
                text = text.replace('error: the theorem', extra+'error: the theorem')
            self.assertTrue(bits_refusal(control, text))
            for invalid in (text.replace('Lib.antt', 'Other.antt'), text.replace(':9', ':8'),
                            text.replace('bits', 'bus'), text.replace(tactic, 'omega'),
                            text.replace(error, 'error: stopped at its own limit'),
                            text.replace(error, 'error: record has no field'),
                            text + '\nerror: parsing failed'):
                self.assertFalse(bits_refusal(control, invalid))
            self.assertFalse(bits_refusal(58 if control == 56 else 56, text))
