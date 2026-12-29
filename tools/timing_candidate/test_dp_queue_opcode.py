"""Read-path projection for the second command, independent of the Rattle prover."""
import unittest

from test_dp_queue_bits import admit,decode


class QueueOpcode(unittest.TestCase):
    def test_opcode_source(self):
        # Representative 64-bit words include all top bytes and nonzero tails.
        # The second 8-byte word at 0x1000 wraps to DMEM offset 0 on XBUS.
        cases = 0
        for full_byte in range(256):
            dmem = bytearray(4096)
            rdram = bytearray(0x2008)
            tail = b"\xff\x29\x27\x7f\x00\xeb\xde"
            dmem[:8] = bytes([full_byte]) + tail
            rdram[0x1000:0x1008] = bytes([full_byte ^ 14]) + tail
            rdram[:8] = b"\xed" + tail
            for xbus in (False,True):
                backing = dmem if xbus else rdram
                correct = full_byte if xbus else full_byte ^ 14
                for offset in range(8):
                    cur = 0xff8 + offset
                    addr = (cur + 8) & 0xffffffff
                    start = (addr // 8 % 2097152) * 8
                    width = 4096 if xbus else 16777216
                    word = bytes(backing[(start + k) % width] for k in range(8))
                    kind = (int.from_bytes(word,"big") >> 56) & 63
                    self.assertEqual(kind,correct % 64)
                    for first in (39,41):
                        bits,count = admit(0b101,3,3,first,kind)
                        expected = [1,0,1,int(first == 41)]
                        if correct in (39,103,167,231):
                            expected.append(0)
                        if correct in (41,105,169,233):
                            expected.append(1)
                        self.assertEqual(decode(bits,count),expected)
                        self.assertLess(bits,1 << count)
                    cases += 1
        self.assertEqual(cases,4096)

    def test_end_and_fallback(self):
        cur = 0xff8
        addr = cur + 8
        dmem = bytes([41])
        rdram = bytes([39])
        for backing,mask in ((dmem,4095),(rdram,16777215)):
            for end in (0x1000,0x1008):
                idx = addr & mask
                kind = backing[idx] % 64 if addr < end and idx < len(backing) else 0
                self.assertEqual(kind,41 if backing is dmem and end > addr else 0)

    def test_opcode_overlay(self):
        check_overlay("dp_queue_opcode",11,
                      {"n64/src/rdp_ops.rt","n64/proofs/Lib.antt",
                       "rdp/src/cmd.rt","rdp/proofs/Lib.antt"})


def check_overlay(name, clauses, paths):
    """Compare the executable tokens in the deleted and inserted Rust lines."""
    import dp_queue as base
    patch = (base.HERE/(name+".patch")).read_text()
    seen = set()
    count = 0
    removable = {"ghost { from native.List use get_or };",
                 "ghost { from Rattle.rattlen64_n64.specs use dp_terminal_tick };"}
    for section in patch.split("--- a/crates/")[1:]:
        path = section.splitlines()[0]
        seen.add(path)
        if not path.endswith(".rt"):
            continue
        count += sum(line.lstrip("+ ").startswith("ensures") for line in section.splitlines()
                     if line.startswith("+"))
        for hunk in section.split("@@\n")[1:]:
            lines = hunk.split("\n@@")[0].splitlines()
            old = "\n".join(s[1:] for s in lines if s.startswith("-"))
            new = "\n".join(s[1:] for s in lines if s.startswith("+") and s[1:] not in removable)
            if base.executable(old+"\n") != base.executable(new+"\n"):
                raise AssertionError("non-contract change in "+path)
    if paths != seen or count != clauses:
        raise AssertionError((seen,count))
