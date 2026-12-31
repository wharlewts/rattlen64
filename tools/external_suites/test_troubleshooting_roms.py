import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from run_troubleshooting_roms import FRAME_LINE, convert_frame, memtest_image, run


class TroubleshootingTests(unittest.TestCase):
    def test_rgba5551_capture_uses_big_endian_channel_order(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw = root / "test.raw"
            raw.write_bytes(bytes.fromhex("f801 07c1 003f"))
            metadata = FRAME_LINE.fullmatch("NEMU64_FRAMEBUFFER width=3 height=1 bpp=2 origin=0x200000")
            target = root / "test.ppm"
            convert_frame(raw, target, metadata)
            self.assertEqual(target.read_bytes(), b"P6\n3 1\n255\n" + bytes.fromhex("ff0000 00ff00 0000ff"))

    def test_refuses_a_substituted_memtest_image(self):
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "n64memtest-v0.9.z64"
            rom.write_bytes(b"unrecognized fixture")
            with self.assertRaisesRegex(ValueError, "pinned release"):
                memtest_image(rom)

    def test_guest_budget_without_menu_is_not_a_boot_observation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            rom = root / "test.z64"
            rom.write_bytes(b"fixture")

            def bounded(args, stdout, **kwargs):
                stdout.write(b"NEMU64_DONE reason=budget steps=10\n")
                return subprocess.CompletedProcess(args, 0)

            with patch("run_troubleshooting_roms.subprocess.run", side_effect=bounded):
                result = run(root / "runner", root, "systemcrash", rom, 10, "default", 1)
            self.assertEqual(result["status"], "ERROR")


if __name__ == "__main__":
    unittest.main()
