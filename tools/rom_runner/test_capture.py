"""Integration checks against a built rom_runner using synthetic MIPS programs."""
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest


RUNNER = Path(os.environ.get("ROM_RUNNER", Path(__file__).parent / "target/release/rom_runner"))
PIXELS = bytes.fromhex("f00dfaffc0ffeeff")
# KSEG1 PI writes set DRAM_ADDR, CART_ADDR, and WR_LEN for an 8-byte transfer.
COPY = (0x3C08A460, 0x3C090010, 0xAD090000, 0x3C091000,
        0x35291100, 0xAD090004, 0x34090007, 0xAD09000C)


@unittest.skipUnless(RUNNER.is_file(), "Build rom_runner --release or set ROM_RUNNER")
class Capture(unittest.TestCase):
    def capture(self, words, pipeline=True, budget=20_000):
        data = bytearray(0x1108)
        data[:4] = bytes.fromhex("80371240")
        struct.pack_into(">I", data, 8, 0x80001000)
        program = (*words, 0x1000FFFF, 0)  # beq zero,zero,self / nop
        struct.pack_into(f">{len(program)}I", data, 0x1000, *program)
        data[0x1100:] = PIXELS
        with tempfile.TemporaryDirectory() as tmp:
            rom, fb = Path(tmp) / "probe.z64", Path(tmp) / "out.rgba"
            rom.write_bytes(data)
            cmd = [RUNNER.resolve(), rom, str(budget), fb, "2", "1"]
            if pipeline:
                cmd.append("--pipeline")
            output = subprocess.check_output(cmd, text=True, timeout=10)
            result = re.search(r"steps=(\d+) halt=(\w+)", output)
            self.assertIsNotNone(result, output)
            return int(result[1]), result[2], fb.read_bytes()

    def test_pi(self):
        for pipeline in (False, True):
            with self.subTest(pipeline=pipeline):
                _, reason, fb = self.capture(COPY, pipeline)
                self.assertEqual((reason, fb), ("self_loop", PIXELS))

    def test_busy_at_budget(self):
        self.assertEqual(self.capture(COPY, budget=14), (14, "budget", bytes(8)))

    def test_si(self):
        # Write SI_PIF_ADDR_WR64B with the PIF RAM address.
        steps, reason, _ = self.capture((0x3C08A480, 0x3C091FC0, 0x352907C0, 0xAD090010))
        self.assertEqual(reason, "self_loop")
        self.assertGreater(steps, 1000)

    def test_rsp(self):
        # BREAK at IMEM+128, then clear SP_STATUS.HALT.
        words = (0x3C08A400, 0x3409000D, 0xAD091080,
                 0x3C08A404, 0x34090001, 0xAD090010)
        steps, reason, _ = self.capture(words)
        self.assertEqual(reason, "self_loop")
        self.assertGreater(steps, 32)


if __name__ == "__main__":
    unittest.main()
