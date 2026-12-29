"""Offline instruction, serialization and diagnostic checks for next_advance."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import zlib

import advance
import check_advance as check

SI, MI, OUT = 0xa4800000, 0xa4300008, 0x803fd800
NONCE = 0x1122334455667788


class Script:
    """Logical MMIO device. Only a completed, acknowledged write frees the port."""
    def __init__(self, delta=56, busy=3, fault=None):
        self.mem = {MI: 0, SI+24: 0}
        self.delta = delta
        self.busy = busy
        self.fault = fault
        self.pending = False
        self.bases = []
        self.reads = 0
        self.remaining = 0
        self.script = []
        self.acks = 0

    def read(self, addr):
        if addr == SI+24:
            self.reads += 1
            if self.pending:
                if self.script:
                    return self.script.pop(0)
                if self.remaining:
                    self.remaining -= 1
                    return 1
                self.mem[MI] = 0 if self.fault == "mi" else 2
                self.mem[SI+24] = 4096
                self.mem[SI] = self.bases[-1] + self.delta
        if addr == SI and self.fault == "wrong-base":
            return self.mem[addr] ^ 4
        return self.mem[addr]

    def write(self, addr, value):
        if addr == SI+16:
            if self.pending or value != 0x1fc007c0 or self.mem[MI] or self.mem[SI+24]:
                raise ValueError("unsafe or overlapping write")
            src = self.mem[SI]
            if src != advance.BASES[len(self.bases)] or src % 64:
                raise ValueError("wrong DMA base")
            buf = 0xa0000000 | src
            if [self.mem[buf+i] for i in range(-4, 68, 4)] != [
                    0x1357, 0xfe000000, *([0]*15), 0x2468]:
                raise ValueError("unexpected source bytes or guards")
            self.bases.append(src)
            self.pending = True
            self.remaining = self.busy
            if type(self.fault) is int:
                self.mem[buf+self.fault] ^= 1
        elif addr == SI+24:
            if value or self.remaining:
                raise ValueError("bad acknowledgement")
            self.pending = False
            self.acks += 1
            self.mem[MI] = 0
            self.mem[SI+24] = 8 if self.fault == "sticky" else 0
        elif addr == SI:
            if self.pending:
                raise ValueError("address change during service")
            self.mem[addr] = value
        elif (OUT <= addr < OUT+296 or any((0xa0000000 | b)-4 <= addr <= (0xa0000000 | b)+64
                                           for b in advance.BASES)):
            self.mem[addr] = value
        else:
            raise ValueError(f"unexpected store to {addr:#x}")

    def run(self):
        # Direct execution of the checked MIPS subset, including branch delay slots.
        r = [0]*32
        r[4] = OUT
        pc, following = 0, 1
        for _ in range(750000):
            if pc == -1:
                return [self.mem.get(OUT+i*4, 0xdeadbeef) for i in range(74)]
            w = check.WORDS[pc]
            op, s, t, d = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31
            x, y = r[s], r[t]
            imm = w & 65535
            offset = imm - 65536 if imm >= 32768 else imm
            after = following + 1
            if w in (0, 15):
                pass
            elif w == 0x03e00008:
                after = -1
            elif op == 0:
                r[d] = {37: x | y, 38: x ^ y}[w & 63]
            elif op in (4, 5):
                if (x == y) == (op == 4):
                    after = pc+1+offset
            elif op == 35:
                r[t] = self.read(x+offset)
            elif op == 43:
                self.write(x+offset, y)
            else:
                r[t] = {9: (x+offset) & 0xffffffff, 12: x & imm,
                        13: x | imm, 14: x ^ imm, 15: imm << 16}[op]
            pc, following = following, after
        raise ValueError("instruction budget")


def log(words, corrupt=False):
    blob = struct.pack(">3IQ7I", 0x4e363450, 1, 3016, NONCE, 1, 8 << 20, 74, 0, 75, 0, 0)
    for seq, (k, w) in enumerate(zip(advance.KEYS, words, strict=True), 1):
        blob += struct.pack(">8IQ", seq+int(corrupt), *k, 0, 0, 0, w, 0, NONCE)
    blob += b"END!"
    blob += struct.pack(">I", zlib.crc32(blob))
    return (b"RATTLEN64_PIPELINE enabled\nRATTLEN64_WARM_PRIMER steps=1\nN64P "
            + blob.hex().encode() + b"\nNEMU64_DONE reason=emux_exit steps=20 pc=0\n")


class AdvanceTests(unittest.TestCase):
    def test_linked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            targets = [path / (n+ext) for n in check.PAIR for ext in (".z64", ".dis")]
            subprocess.run(["make", "-s", "BUILD_DIR="+tmp, *targets], check=True,
                           cwd=Path(__file__).resolve().parent, timeout=120)
            for name in check.PAIR:
                check.check(path / name)
            self.assertEqual(check.WORDS.count(check.ISSUE), 4)
            dis = targets[1].read_text()
            rom = bytearray(targets[0].read_bytes())
            for pos in range(0x1290, 0x1290+len(check.KERNEL), 4):
                rom[pos] ^= 1
                with self.assertRaises(ValueError):
                    check.check_image(dis, rom)
                rom[pos] ^= 1
            with self.assertRaises(ValueError):
                check.check_image(dis.replace("probe_advance_end", "moved"), rom)

    def test_predictions(self):
        for name, delta in (("base", 0), ("last_beat", 56), ("end", 64), (None, 0x1000038)):
            for n, bracket in enumerate(("complete", "boundary", "busy")):
                dev = Script(delta, n)
                report = advance.diagnose(dev.run())
                self.assertTrue(report["valid"])
                self.assertEqual(report["matches"], [name] if name else [])
                self.assertEqual(dev.bases, list(advance.BASES))
                self.assertEqual(dev.acks, 4)
                self.assertEqual(dev.mem[SI], advance.MARKER)
                self.assertTrue(all(t["bracket"] == bracket for t in report["trials"]))

    def test_timeout(self):
        stalled = Script(busy=40000)
        self.assertFalse(advance.diagnose(stalled.run())["valid"])
        self.assertEqual(stalled.reads, 4+2*16384)
        self.assertEqual((len(stalled.bases), stalled.acks), (1, 0))
        late = Script(busy=16386)
        self.assertFalse(advance.diagnose(late.run())["valid"])
        self.assertEqual((len(late.bases), late.acks), (1, 1))

    def test_fail_closed(self):
        for fault in ("sticky", "mi", "wrong-base", *range(-4, 68, 4)):
            dev = Script(fault=fault)
            self.assertFalse(advance.diagnose(dev.run())["valid"])
            self.assertEqual(len(dev.bases), 0 if fault == "wrong-base" else 1)
        for status in (1, 2, 8, 4096):
            dev = Script()
            dev.mem[SI+24] = status
            self.assertFalse(advance.diagnose(dev.run())["valid"])
            self.assertFalse(dev.bases)
        for sequence in ([4096, 1], [1, 0], [1, 1, 9], [1, 4104]):
            dev = Script(busy=0)
            dev.script = sequence
            self.assertFalse(advance.diagnose(dev.run())["valid"])
            self.assertEqual(len(dev.bases), 1)

    def test_mixed_and_invalid(self):
        words = Script().run()
        words[3+15] += 8
        report = advance.diagnose(words)
        self.assertTrue(report["valid"])
        self.assertFalse(report["matches"])
        self.assertEqual(report["differences"]["last_beat"]["ack"], 1)
        for k in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 13, 14, 16, 17, 71, 72, 73):
            bad = words.copy()
            bad[k] ^= 8
            self.assertIsNone(advance.diagnose(bad)["differences"])

    def test_transport(self):
        words = Script().run()
        data = log(words)
        self.assertEqual(advance.decode(data, NONCE)["words"], words)
        for bad in (log(words, True), data.replace(b"41445631", b"41445630"),
                    data.replace(b"steps=20", b"steps=50000001"), data + data):
            with self.assertRaises(ValueError):
                advance.decode(bad, NONCE)
        with self.assertRaises(ValueError):
            advance.decode(data, NONCE ^ 1)
        with self.assertRaises(ValueError):
            advance.decode(data, NONCE, warm=False)


if __name__ == "__main__":
    unittest.main()
