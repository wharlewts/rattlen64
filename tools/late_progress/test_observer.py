"""Software-only synthetic IPL3 programs exercise the actual host recording boundary."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from tools.late_progress.report import split, vector


@unittest.skipUnless(os.getenv("LATE_RUNNER") and os.getenv("FOCUS_RUNNER"),
                     "set LATE_RUNNER and FOCUS_RUNNER to the two diagnostic builds")
class Host(unittest.TestCase):
    def run_case(self, code, budget=16, pad=b"", extra=()):
        data = bytearray(4096)
        data[:4] = bytes.fromhex("80371240")
        struct.pack_into(f">{len(code)}I", data, 64, *code)
        runner = os.environ["FOCUS_RUNNER" if extra else "LATE_RUNNER"]
        with tempfile.TemporaryDirectory() as tmp:
            rom, stream = Path(tmp) / "rom", Path(tmp) / "pad"
            rom.write_bytes(data)
            stream.write_bytes(pad)
            return subprocess.check_output([runner, "--c1", rom, stream, str(budget),
                                            "1", "4", *map(str, extra)], timeout=30)

    def test_loop(self):
        # Taken self-branch, taken back edge to another PC, never-taken self-branch.
        for code, expected in (([0x1000ffff, 0], 8), ([0, 0x1000fffe, 0], 0),
                               ([0x1400ffff, 0], 0)):
            _, rows, _ = split(self.run_case(code))
            self.assertEqual([r["loops"] for r in rows], [expected])
            self.assertEqual(rows[0]["longest"], expected)

    def test_fault_and_delay_slot(self):
        # SW zero to unmapped address zero. A delay-slot store retains the branch EPC.
        for code in ([0xac000000], [0x1000ffff, 0xac000000]):
            _, _, events = split(self.run_case(code, len(code)))
            trap, = events["TRAP"]
            self.assertTrue(vector(trap))
            self.assertEqual((trap[0], trap[1], trap[4], trap[5]),
                             (len(code), 3, 0xffffffffa4000040, 0))

    def test_commands(self):
        # Uncached SetFillColor. Only the second list includes SyncFull.
        for end in (0x808, 0x810):
            code = [0x3c08a000, 0x3c093700, 0xad090800, 0x3c092900, 0xad090808,
                    0x3c08a410, 0x34090800, 0xad090000, 0x34090000 | end, 0xad090004]
            _, rows, _ = split(self.run_case(code))
            self.assertEqual((rows[0]["dp"], rows[0]["sync"]), (10, 10 if end == 0x810 else 0))

    def test_channel_zero(self):
        for packet, reply in ((0x0401, True), (0x0300, False)):
            code = [0x3c08bfc0, 0x350807c0, 0x3c09ff01, 0x35290000 | packet,
                    0xad090000, 0x3c09fe00, 0xad090008, 0x34090001, 0xad09003c,
                    0x3c08a480, 0x3c091fc0, 0x352907c0, 0xad090004]
            _, rows, events = split(self.run_case(code, pad=bytes.fromhex("10000000")))
            self.assertEqual(events["PACKET"], [[13, 0, 1, packet & 255, packet >> 8]])
            self.assertEqual(events["DMA"], [[13, 1, 1]])
            self.assertEqual(rows[0]["start"], 13 if reply else 0)

    def test_cache_watch(self):
        # Cached nonzero word followed by a byte clear. Neither writes through.
        code = [0x3c088000, 0x34090102, 0xad090800, 0xa1000803]
        raw = self.run_case(code, 4, extra=(1, 4, 2048))
        changes = [line.split() for line in raw.splitlines() if line.startswith(b"WATCH ")]
        self.assertEqual([(int(c[1]), int(c[3]), int(c[4])) for c in changes],
                         [(1, 0, 0), (3, 258, 0), (4, 256, 0)])
        self.assertEqual(len([x for x in raw.splitlines() if x.startswith(b"POST ")]), 4)
        for args in ((0, 1, 0), (2, 1, 0), (1, 4, 1), (1, 4, 8388608), (1, 2000002, 0)):
            self.assertEqual(self.run_case(code, extra=args).splitlines()[-1], b"ROM_ERROR invalid interval")

    def test_fpe_operand(self):
        # Install MTC1 r9,F0 and TRUNC.W.S F0,F0 at KSEG0. Compare +infinity and +1.
        for upper in (0x7f80, 0x3f80):
            code = [0x3c08a000, 0x3c094489, 0xad090000, 0x3c094600, 0x3529000d, 0xad090004,
                    0x3c090000 | upper, 0x3c088000, 0x01000008, 0]
            raw = self.run_case(code, 12, extra=(11, 12, 0))
            preview, = [s for s in raw.splitlines() if s.startswith(b"COP1 12 ")]
            self.assertEqual(list(map(int, preview.split()[2:9])),
                             [0xffffffff80000004, 16, 0, 0, 13, upper << 16, upper << 16])
            if upper == 0x7f80:
                self.assertIn(b"FCSR 12 131072\n", raw)
                self.assertIn(b"TRAP 12 15 ", raw)
            else:
                self.assertNotIn(b"FCSR ", raw)
                self.assertNotIn(b"TRAP ", raw)

    def test_flagged(self):
        # Flagged packet consumes ch0, then skip ch1..3. EEPROM INFO has RX
        # flags set before dispatch, cleared by the guest-visible response.
        for tx in (0x41, 0x81, 0xc1):
            code = [0x3c08bfc0, 0x350807c0, 0x3c090000 | tx << 8 | 0x81,
                    0xad090000, 0x34090001, 0xad090004, 0x3c09c300, 0xad090008,
                    0x34090001, 0xad09003c, 0x3c08a480, 0x3c091fc0, 0x352907c0, 0xad090004]
            _, _, events = split(self.run_case(code))
            self.assertEqual(events["PACKET"], [[14, 4, 1, 0, 3]])

    def test_previews(self):
        # Jump from IPL3 to a single installed KSEG0 instruction.
        for word in (0x68020000, 0x6c020000, 0x0100f809, 0x04100000, 0x04110000,
                     0x04120000, 0x04130000, 0x04000000, 0x0100000a):
            code = [0x3c08a000, 0x3c090000 | word >> 16, 0x35290000 | word & 65535,
                    0xad090000, 0x3c088000, 0x01000008, 0]
            raw = self.run_case(code, 8, extra=(8, 8, 0))
            self.assertIn(b"POST 8 18446744071562067968 ", raw)
            with self.subTest(word=hex(word)):
                self.assertEqual(b"OP 8 " in raw, word not in (0x04000000, 0x0100000a))

    def test_k0_visibility(self):
        # Cache JR ra, replace the backing word with LW r24,0(r8), revisit
        # the same PC after writing Config.K0. Check the actual load result too.
        for k0 in (3, 2):
            code = [0x3c0aa000, 0x3c0903e0, 0x35290008, 0xad490000, 0x3c088000,
                    0x0100f809, 0, 0x3c098d18, 0xad490000, 0x34090000 | k0,
                    0x40898000, 0, 0, 0, 0x01000008, 0]
            raw = self.run_case(code, 19, extra=(1, 19, 0))
            op, = [x.split() for x in raw.splitlines() if x.startswith(b"OP 19 ")]
            post, = [x.split() for x in raw.splitlines() if x.startswith(b"POST 19 ")]
            self.assertEqual(int(post[6]) & 0xffffffff, 0x8d180000 if k0 == 2 else 0)
            self.assertEqual(int(op[3]), 35 if k0 == 2 else 0)
