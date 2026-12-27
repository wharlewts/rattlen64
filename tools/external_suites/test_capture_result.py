"""Capture termination checks independent of framebuffer contents."""
import unittest

from run_external_suites import capture_result

BANNER = "RATTLEN64_PIPELINE enabled\n"
DIAG = "VI_DIAGNOSTIC requested=0 actual=4 rgba=true\n"
RESULT = ("ROM_RESULT boot_pc=0x80001000 final_pc=0xFFFFFFFF80001D50 "
          "steps=500 halt=budget vi_origin=0x00100000 vi_width=320 "
          "fb_phys=0x100000 fb_nonbg=27 r30=0x0000000000000000\n")


class CaptureResult(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(capture_result(RESULT, 500, False), (500, "budget", 0x100000))
        for reason in ("vi_loop", "self_loop"):
            out = BANNER + DIAG + RESULT.replace("budget", reason)
            self.assertEqual(capture_result(out, 501, True, True), (500, reason, 0x100000))

    def test_duplicate_failed_and_truncated_captures(self):
        for bad in ("", "ROM_ERROR bad\n" + RESULT, RESULT * 2, BANNER + RESULT,
                    DIAG + RESULT, RESULT + "extra\n", RESULT.replace("500", "0"),
                    RESULT.replace("500", "499"), RESULT.replace("500", "501"),
                    RESULT.replace("budget", "vi_field"), RESULT.replace("budget", "other"),
                    RESULT.replace("r30=", "steps=2 r30=")):
            with self.subTest(log=bad), self.assertRaises(ValueError):
                capture_result(bad, 500, False)

    def test_filtered_capture_identity(self):
        for bad in (BANNER + RESULT, BANNER * 2 + DIAG + RESULT,
                    BANNER + DIAG * 2 + RESULT, BANNER + DIAG.replace("=0", "=2") + RESULT,
                    BANNER + DIAG + RESULT.replace("fb_phys=0x100000", "fb_phys=0x200000")):
            with self.subTest(log=bad), self.assertRaises(ValueError):
                capture_result(bad, 500, True, True)
