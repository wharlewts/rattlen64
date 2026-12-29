"""Audit the optional six-opcode overlay against its immediate predecessor."""
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from imm6_build import imm6_tree, IMM6
from prove_repeat_lw import MASKED, materialize, tree_digest
from test_repeat_preserve_scope import definitions, body, step_clauses


class ImmediateScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name)
        cls.old = materialize(root/"old",MASKED)
        cls.new = imm6_tree(root/"new")

    def test_source_delta(self):
        self.assertEqual(tree_digest(self.new),IMM6)
        changed = {str(f.relative_to(self.old)) for f in self.old.rglob("*") if f.is_file()
                   and f.read_bytes()!=(self.new/f.relative_to(self.old)).read_bytes()}
        self.assertEqual(changed,{"n64/src/lib.rt","n64/specs/Lib.antt","n64/proofs/Lib.antt",
                                  "vr4300/proofs/Lib.antt","vr4300/src/alu.rt","vr4300/src/lib.rt"})
        for name in changed:
            if name.endswith(".rt"):
                self.assertEqual(body(self.new/name),body(self.old/name))
                before,after = [(tree/name).read_text() for tree in (self.old,self.new)]
                def clauses(text):
                    return re.findall(r"ensures\s*\{([^{}]*)\}",text)
                self.assertLessEqual(set(clauses(before)),set(clauses(after)))

    def test_statement_delta(self):
        before,after = map(definitions,[self.old,self.new])
        self.assertLessEqual(before.items(),after.items())
        self.assertEqual(set(after)-set(before),{"execute_imm6","step_imm6_fetch_uncached"})
        old,new = map(step_clauses,[self.old,self.new])
        self.assertEqual(len(old),22)
        self.assertEqual(new,{**old,23:"step_imm6_fetch_uncached self.old self.new"})
        fetch = after["step_imm6_fetch_uncached"]
        for term in ("pre.power_on.pipeline_timing ≡ false","pre.rsp.halted ≡ true",
                     "(pre.cop0.status / 8) % 4 ≡ 0","pre.cop0.status % 8 ≢ 1",
                     "0xFFFF_FFFF_A000_0000 ≤ pre.cpu.pc","pre.cpu.pc % 4 ≡ 0",
                     "pp + 4 ≤ 0x03F0_0000","word ≡ word_at pre.bus.rdram pp",
                     "post.cpu.pc ≡ pre.cpu.next_pc","post.cpu.in_delay_slot ≡ false",
                     "post.cpu.exc_raised ≡ 0","post.cache ≡ pre.cache",
                     "post.bus.mi.mode ≡ pre.bus.mi.mode","post.bus.rdram ≡ pre.bus.rdram"):
            self.assertIn(term,fetch)
        self.assertNotIn("pre.cpu.exc_raised",fetch)
        self.assertNotIn("bit_and pre.bus.mi.mode",fetch)

    def test_opcode_partition(self):
        low = "(word / 67108864 ≢ 9 → 11 < word / 67108864)"
        high = "(word / 67108864 ≢ 25 → word / 67108864 < 16)"
        spec = definitions(self.new)
        accepted = {op for op in range(64) if (op==9 or op>11) and (op==25 or op<16)}
        self.assertEqual(accepted,{9,12,13,14,15,25})
        for name in ("execute_imm6","step_imm6_fetch_uncached"):
            text = spec[name]
            self.assertIn(low+" → "+high+" →",text)
            self.assertIn("gpr_is pre.cpu.gpr (base_field word) base",text)
            self.assertIn("(0 < rt_field word →",text)
            self.assertIn("0 < i → i ≢ rt_field word →",text)
            outputs = re.findall(r"word / 67108864 ≡ (\d+) → get_elem\? post.cpu.gpr \(rt_field word\)",text)
            self.assertEqual(sorted(map(int,outputs)),sorted(accepted))

    def test_sign_and_width_formulas(self):
        # Check every immediate against byte conversions at four carry boundaries.
        def signed_word(v):
            return int.from_bytes((v%2**32).to_bytes(4,"big"),"big",signed=True)%2**64
        for imm in range(65536):
            signed = int.from_bytes(imm.to_bytes(2,"big"),"big",signed=True)
            self.assertEqual(imm*65536+imm//32768*18446744069414584320,signed_word(imm*65536))
            for base in (0,2**31-1,2**64-2**31,2**64-1):
                low = (base+imm+imm//32768*4294901760)%4294967296
                self.assertEqual(low+low//2147483648*18446744069414584320,signed_word(base+signed))
                self.assertEqual((base+imm+imm//32768*18446744073709486080)%18446744073709551616,
                                 (base+signed)%2**64)


if __name__=="__main__":
    unittest.main()
