"""Offline instruction-level fixtures for the standalone SI one-shot."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import zlib

import busy
import check_busy as check


ARM, PI, SI, MI = 0xB3F00F80, 0xA4600010, 0xA4800000, 0xA4300008
SRC, OUT, NONCE = 0xA02B0100, 0x803FDC00, 0x803FDB00
HI, LO = 0xF4250301, 0xABCDE012


class Fixture:
    """Preseeded aligned mailbox and scriptable SI, indexed by status reads."""
    def __init__(self, hi=HI, lo=LO):
        self.mem = {ARM: busy.MAGIC, ARM+4: hi, ARM+8: lo, ARM+12: 0xBDAAACCE,
                    ARM+64: hi, ARM+68: lo, NONCE: hi, NONCE+4: lo, PI: 0, MI: 0, SI+24: 0}
        self.readonly = set()
        self.cart_stores = []
        self.latch = None
        self.commands = []
        self.acks = 0
        self.si_reads = 0
        self.polls = 0
        self.early = [1, 1]
        self.control_script = []
        self.corrupt = None
        self.error = 8
        self.stuck = False

    def read(self, addr):
        if ARM <= addr <= ARM+68 and self.latch is not None:
            value, self.latch = self.latch, None
            return value
        if addr == SI+24:
            self.si_reads += 1
            if self.polls:
                self.polls -= 1
                if self.polls == 0 and not self.stuck:
                    self.mem[SI+24] = 4096 | (self.mem[SI+24] & 8)
                    self.mem[MI] = 2
            if len(self.commands) == 1 and self.control_script:
                return self.control_script.pop(0)
        return self.mem[addr]

    def write(self, addr, value):
        if addr in range(ARM, ARM+16, 4):
            self.cart_stores.append((addr, value))
            self.latch = value
            if addr not in self.readonly:
                self.mem[addr] = value
        elif addr == SI+24 and value == 0:
            self.acks += 1
            self.mem[SI+24] &= ~4096
            self.mem[MI] = 0
        elif addr == SI+16:
            self.command(value)
        elif addr == SI or SRC-4 <= addr <= SRC+128 or OUT <= addr < OUT+128:
            self.mem[addr] = value
        else:
            raise ValueError(f"unexpected write {addr:#x}")

    def command(self, value):
        if self.cart_stores != [(ARM+4*i, 0) for i in range(4)] or any(
                self.mem[ARM+4*i] for i in range(4)):
            raise ValueError("SI before consumption")
        if self.mem[SI] != busy.ADDR or value != 0x1fc007c0:
            raise ValueError("unexpected endpoint")
        if [self.mem[SRC+4*i] for i in range(32)] != [0xfe000000, *([0]*15)]*2:
            raise ValueError("unexpected input")
        self.commands.append(value)
        if len(self.commands) == 3:
            self.mem[SI+24] |= self.error
        else:
            self.mem[SI+24] = self.early[len(self.commands)-1]
            self.polls = 3
        if self.corrupt is not None:
            self.mem[self.corrupt] ^= 1

    def run(self, warm=1, ram=8 << 20):
        # Execute linked words in the 32-bit subset used here. Branches have
        # a delay slot. This harness makes no timing or physical bus claims.
        regs = [0]*32
        regs[4:8] = [OUT, warm, ram, NONCE]
        pc, target = 0, None
        for _ in range(500000):
            if pc == -1:
                if not regs[2]:
                    return None
                return [self.mem.get(OUT+4*i, 0xdeadbeef) for i in range(32)]
            op = check.WORDS[pc]
            code, s, t, d = op >> 26, op >> 21 & 31, op >> 16 & 31, op >> 11 & 31
            v, w, imm = regs[s], regs[t], op & 65535
            offset = imm if imm < 32768 else imm - 65536
            nxt, target = (pc+1 if target is None else target), None
            if op in (0, 15):
                pass
            elif op == 0x03e00008:
                target = -1
            elif code == 0:
                regs[d] = {37: v | w, 38: v ^ w, 43: int(v < w)}[op & 63]
            elif code in (4, 5):
                if (v == w) == (code == 4):
                    target = pc + offset + 1
            elif code == 35:
                regs[t] = self.read(v + offset)
            elif code == 43:
                self.write(v + offset, w)
            else:
                regs[t] = {9: (v + offset) & 0xffffffff, 12: v & imm,
                           13: v | imm, 14: v ^ imm, 15: imm << 16}[code]
            regs[0] = 0
            pc = nxt
        raise ValueError("instruction limit")


def block(words, nonce=(HI << 32) + LO):
    blob = struct.pack(">3IQ7I", 0x4e363450, 1, 1336, nonce, 1, 8 << 20, 32, 0, 33, 0, 0)
    for seq, (key, value) in enumerate(zip(busy.KEYS, words), 1):
        blob += struct.pack(">8IQ", seq, *key, 0, 0, 0, value, 0, nonce)
    blob += b"END!"
    return blob + struct.pack(">I", zlib.crc32(blob))


class TestBusy(unittest.TestCase):
    def test_linked(self):
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            targets = [tree / (busy.NAME + ext) for ext in (".dis", ".bin")]
            subprocess.run(["make", "-s", "OBSERVE=", "BUILD_DIR="+directory, *targets],
                           cwd=busy.HERE, check=True, timeout=120)
            image = bytes(4096) + check.check(tree).read_bytes()
            dis = targets[0].read_text()
            for i in (4096, 0x1290, 0x1290+check.WORDS.index(0xAD0C0010)*4, len(image)-1):
                bad = bytearray(image)
                bad[i] ^= 1
                with self.assertRaises(ValueError):
                    check.check_image(dis, bad)
            with self.assertRaises(ValueError):
                check.check_image(dis.replace("ad0c0010", "ad0c0004"), image)

    def test_boot_gate(self):
        for args in ((0,), (2,), (1, 4 << 20)):
            f = Fixture()
            self.assertIsNone(f.run(*args))
            self.assertEqual((f.cart_stores, f.si_reads), ([], 0))
        for hi, lo in ((0, LO), (HI, 0)):
            f = Fixture(hi, lo)
            self.assertIsNone(f.run())
            self.assertEqual((f.cart_stores, f.si_reads), ([], 0))

    def test_arm_gate(self):
        for offset in (0, 4, 8, 12, 64, 68):
            f = Fixture()
            f.mem[ARM+offset] ^= 1
            self.assertIsNone(f.run())
            self.assertEqual((f.cart_stores, f.si_reads), ([], 0))
        for status in (1, 2, 4):
            f = Fixture()
            f.mem[PI] = status
            self.assertIsNone(f.run())
            self.assertEqual((f.cart_stores, f.si_reads), ([], 0))
        for dropped in ([0], [4], [8], [12], [0, 4, 8, 12]):
            f = Fixture()
            f.readonly = {ARM+i for i in dropped}
            self.assertIsNone(f.run())
            self.assertEqual((f.si_reads, f.acks), (0, 0))

    def test_one_shot(self):
        f = Fixture()
        words = f.run()
        result = busy.diagnose(words)
        self.assertTrue(result["valid"])
        self.assertEqual(result["unresolved"], 0)
        self.assertEqual(len(f.commands), 3)
        self.assertEqual(f.acks, 4)
        before = (f.si_reads, f.acks, len(f.cart_stores))
        self.assertIsNone(f.run())
        self.assertEqual((f.si_reads, f.acks, len(f.cart_stores)), before)

    def test_different_error_response(self):
        f = Fixture()
        f.error = 0
        result = busy.diagnose(f.run())
        self.assertTrue(result["valid"])
        self.assertEqual(result["unresolved"], 4)

    def test_gates(self):
        for reg, value in ((SI+24, 1), (SI+24, 2), (SI+24, 8), (SI+24, 4096), (MI, 2)):
            f = Fixture()
            f.mem[reg] = value
            self.assertEqual(f.run()[0], 1)
            self.assertEqual((len(f.commands), f.acks), (0, 1))
        for early in (0, 2, 3, 8, 9, 4096, 4097):
            f = Fixture()
            f.early[1] = early
            self.assertFalse(busy.diagnose(f.run())["valid"])
            self.assertEqual(len(f.commands), 2)
        for early in (0, 9, 3, 4097):
            f = Fixture()
            f.early[0] = early
            self.assertEqual(f.run()[0], 13)
            self.assertEqual(len(f.commands), 1)

    def test_all_control_pairs(self):
        nominal = Fixture().run()
        statuses = [i for i in range(0x100c) if not i & ~0x100b]
        self.assertEqual(len(statuses), 16)
        for first in statuses:
            for second in statuses:
                allowed = (first, second) in ((1, 1), (1, 4096), (4096, 4096))
                f = Fixture()
                f.control_script = [first, second]
                words = f.run()
                self.assertEqual(words[6:9], [first, 0, second])
                self.assertEqual(words[0], busy.MAGIC if allowed else 13)
                self.assertEqual(len(f.commands), 3 if allowed else 1)
                self.assertIs(busy.diagnose(words)["reissue_observed"], True if allowed else None)
                nominal[6], nominal[8] = first, second
                self.assertEqual(busy.diagnose(nominal)["valid"], allowed)

    def test_control_poll_and_completion(self):
        for status in (0, 2, 3, 8, 9, 4097, 4104):
            f = Fixture()
            f.control_script = [1, 1, 1, status]
            self.assertEqual(f.run()[0], 13)
            self.assertEqual(len(f.commands), 1)
        for script in ([1, 4096, 1], [4096, 4096, 1], [1, 1, 4096, 1]):
            f = Fixture()
            f.control_script = script
            self.assertEqual(f.run()[0], 15)
            self.assertEqual(len(f.commands), 1)

    def test_reissue_observation(self):
        f = Fixture()
        f.early[1] = 4096
        skipped = busy.diagnose(f.run())
        self.assertFalse(skipped["valid"])
        self.assertIs(skipped["reissue_observed"], False)
        words = Fixture().run()
        words[20] = 4097
        invalid = busy.diagnose(words)
        self.assertFalse(invalid["valid"])
        self.assertIs(invalid["reissue_observed"], True)

    def test_guards_and_timeout(self):
        for offset in range(-4, 132, 4):
            f = Fixture()
            f.corrupt = SRC + offset
            self.assertIn(f.run()[0], (16, 17))
            self.assertEqual((len(f.commands), f.acks), (1, 2))
        f = Fixture()
        f.stuck = True
        words = f.run()
        self.assertEqual((len(f.commands), f.acks, words[0]), (1, 2, 14))
        self.assertFalse(busy.diagnose(words)["cleanup"])

    def test_packet(self):
        words = Fixture().run()
        nonce = (HI << 32) + LO
        data = block(words)
        self.assertEqual(busy.packet(data, nonce), words)
        for offset in (8, 20, 24, 28, 48, 52, 56, 60, 64, 68, 76, 80, 84):
            bad = bytearray(data[:-4])
            bad[offset] ^= 1
            with self.assertRaises(ValueError):
                busy.packet(bad+struct.pack(">I", zlib.crc32(bad)), nonce)
        with self.assertRaises(ValueError):
            busy.packet(data, nonce ^ 1)
        with self.assertRaises(ValueError):
            busy.packet(data[:-4]+bytes(4), nonce)


if __name__ == "__main__":
    unittest.main()


class GuardedCapture(unittest.TestCase):
    def test_stopped_on_address_readback(self):
        import json
        from pathlib import Path
        archive = Path(__file__).resolve().parents[2] / "docs/validation/hourly-busy.json"
        record = json.loads(archive.read_bytes())
        self.assertTrue(record["mailbox_consumed"])
        self.assertEqual(record["unique_nonces"], 2)
        self.assertEqual(record["marker"]["status"], [0] * 12)
        trial = record["trial"]
        self.assertEqual(trial["rom_sha256"], busy.IMAGE_SHA256)
        for k, v in busy.diagnose(trial["words"]).items():
            self.assertEqual(trial[k], v)
        self.assertFalse(trial["valid"])
        self.assertEqual((trial["stage"], trial["unresolved"]), (18, 17))
        self.assertEqual(trial["words"][14], busy.ADDR + 56)
        self.assertEqual(trial["words"][17:29], [0xdeadbeef] * 12)
        self.assertEqual(trial["words"][29:], [0, 0, 0])
