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
    def capture(self, words, pipeline=True, budget=20_000, options=(), error=None, width=2):
        data = bytearray(0x1108)
        data[:4] = bytes.fromhex("80371240")
        struct.pack_into(">I", data, 8, 0x80001000)
        program = (*words, 0x1000FFFF, 0)  # beq zero,zero,self / nop
        struct.pack_into(f">{len(program)}I", data, 0x1000, *program)
        data[0x1100:] = PIXELS
        with tempfile.TemporaryDirectory() as tmp:
            rom, fb = Path(tmp) / "probe.z64", Path(tmp) / "out.rgba"
            rom.write_bytes(data)
            cmd = [RUNNER.resolve(), rom, str(budget), fb, str(width), "1"]
            if pipeline:
                cmd.append("--pipeline")
            output = subprocess.check_output([*cmd, *options], text=True, timeout=10)
            if error is not None:
                self.assertIn("ROM_ERROR " + error, output)
                self.assertFalse(fb.exists())
                return
            result = re.search(r"steps=(\d+) halt=(\w+)", output)
            self.assertIsNotNone(result, output)
            return int(result[1]), result[2], fb.read_bytes()

    def test_expansion_boundary(self):
        # KSEG1 base = 0xA0800000. Store matching nonzero words on either
        # side of the 8 MiB boundary and copy both readbacks to the dump.
        words = (0x3C08A080, 0x3C09ABCD, 0x35294567, 0xAD09FFFC, 0xAD090000,
                 0x8D0AFFFC, 0x8D0B0000, 0x3C0CA010, 0xAD8A0000, 0xAD8B0004)
        for pipeline in (False, True):
            _, reason, raw = self.capture(words, pipeline)
            self.assertEqual(reason, "self_loop")
            self.assertEqual(raw, bytes.fromhex("abcd456700000000"))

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

    # VI_CTRL=RGBA5551, width=2, V_SYNC=525. Write one red and one green pixel.
    display = (0x3C08A440, 0x34090002, 0xAD090000, 0xAD090008,
               0x3409020D, 0xAD090018, 0x3C090010, 0xAD090004,
               0x3C08A010, 0x3C09F801,
               0x352907C1, 0xAD090000)

    def test_invalid_origin_never_uses_default_buffer(self):
        # lui t0,0xA440 / lui t1,0x0080 / sw t1,4(t0) sets VI_ORIGIN to
        # the first byte outside 8 MiB after filling the fallback buffer.
        bad = (*self.display, 0x3C08A440, 0x3C090080, 0xAD090004)
        for mode in (False, True):
            for opts in ((), ("--vi-rgba",), ("--vi-filter",)):
                with self.subTest(pipeline=mode, options=opts):
                    self.capture(bad, pipeline=mode, options=opts, error="invalid framebuffer")

    def test_reserved_scale_bits_do_not_signal_a_render_loop(self):
        # lui t0,0xA440 / ori t1,zero,1024 / xori t1,t1,0x1000
        # sw t1,0x34(t0) / beq zero,zero,-3 / nop
        words = (0x3C08A440, 0x34090400, 0x39291000, 0xAD090034, 0x1000FFFD, 0)
        for pipeline in (False, True):
            steps, halt, _ = self.capture(words, pipeline=pipeline, budget=200100)
            self.assertEqual((steps, halt), (200100, "budget"))

    def test_format_is_opt_in(self):
        raw = self.capture(self.display)
        rgba = self.capture(self.display, options=("--vi-rgba",))
        self.assertEqual(raw[:2], rgba[:2])
        self.assertEqual(raw[2], bytes.fromhex("f80107c100000000"))
        self.assertEqual(rgba[2], bytes.fromhex("ff0000ff00ff00ff"))

    def test_coverage_filter(self):
        # Two full red endpoints and a low-coverage center, five pixels.
        for ctrl in (3, 0x103, 0x203, 0x303):
            words = (0x3C08A440, 0x34090000 | ctrl, 0xAD090000, 0x34090005,
                     0xAD090008, 0x3C090010, 0xAD090004, 0x3C08A010,
                     0x3C09FF00, 0x352900E0, 0xAD090000, 0xAD090010,
                     0x3C091F00, 0xAD090008)
            raw = self.capture(words, width=5, options=("--vi-rgba",))
            aa = self.capture(words, width=5, options=("--vi-filter",))
            self.assertEqual(raw[:2], aa[:2])
            self.assertEqual(raw[2][8], 31)
            self.assertEqual(aa[2][8], 31 if ctrl & 0x200 else 227)
            self.assertEqual(raw[2][:8] + raw[2][9:], aa[2][:8] + aa[2][9:])

    def test_field_target_and_budget(self):
        options = ("--vi-field", "1", "--vi-rgba")
        self.capture(self.display, options=options, error="vi field not reached")
        steps, reason, fb = self.capture(self.display, options=options, budget=2_000_000)
        self.assertEqual(reason, "vi_field")
        self.assertGreater(steps, 1_000_000)
        self.assertEqual(fb, bytes.fromhex("ff0000ff00ff00ff"))

    def test_invalid_arguments(self):
        for options in [("--vi-field",), ("--vi-field", "0"), ("--vi-field", "bad"),
                        ("--vi-rgba", "--vi-rgba"), ("--vi-filter", "--vi-rgba"), ("--pipeline",)]:
            with self.subTest(options=options):
                self.capture(self.display, options=options, error="invalid options")


if __name__ == "__main__":
    unittest.main()
