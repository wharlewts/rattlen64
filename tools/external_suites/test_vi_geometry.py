"""Exact RGB comparisons for raw and VI active-area reference images."""
import unittest
from unittest.mock import patch

from run_external_suites import eval_pixel_vs_png, vi_source_rows


class VideoReference(unittest.TestCase):
    # Two active rows and one inactive row, with 2x horizontal expansion.
    geometry = ("VI_GEOMETRY ctrl=3 width=2 h_start=4 v_start=4 "
                "x_scale=512 y_scale=1024")
    fb = b"abc!def!ghi!jkl!mno!pqr!"
    display = b"abcabcdefdef" * 3 + b"ghighijkljkl" * 3

    def compare(self, pw, ph, pixels, geometry=None):
        with patch("run_external_suites.decode_png_rgb", return_value=(pw, ph, pixels)):
            return eval_pixel_vs_png(self.fb, 2, 3, __file__, geometry or self.geometry)[0]

    def test_truncated_rgb_or_rgba(self):
        with self.assertRaisesRegex(ValueError, "reference size"):
            self.compare(2, 3, b"abc")
        with self.assertRaisesRegex(ValueError, "framebuffer size"):
            eval_pixel_vs_png(self.fb[:-1], 2, 3, __file__, self.geometry)

    def test_native_and_active(self):
        self.assertTrue(self.compare(2, 3, b"abcdefghijklmnopqr"))
        self.assertTrue(self.compare(2, 2, b"abcdefghijkl"))
        self.assertFalse(self.compare(2, 2, b"abcdefghijkX"))

    def test_checked_expansion(self):
        self.assertTrue(self.compare(4, 6, self.display))
        for pos in (0, 3, 12, 35, len(self.display) - 1):
            with self.subTest(pos=pos):
                changed = bytearray(self.display)
                changed[pos] ^= 1
                self.assertFalse(self.compare(4, 6, changed))

    def test_second_copy_of_doubled_rows_is_checked(self):
        doubled = b"abcdefabcdefghijklghijklmnopqrmnopqr"
        self.assertTrue(self.compare(2, 6, doubled))
        self.assertFalse(self.compare(2, 6, doubled.replace(b"fabcdef", b"fXbcdef")))

    def test_reject_missing_malformed_and_unsupported_geometry(self):
        for bad in ("", self.geometry + "\n" + self.geometry,
                    self.geometry.replace("ctrl=3", "ctrl=67"),
                    self.geometry.replace("ctrl=3", "ctrl=2"),
                    self.geometry.replace("width=2", "width=4"),
                    self.geometry.replace("v_start=4", "v_start=5"),
                    self.geometry.replace("v_start=4", "v_start=8"),
                    self.geometry.replace("x_scale=512", "x_scale=66048")):
            with self.subTest(bad=bad):
                self.assertIsNone(vi_source_rows(bad, 2, 3, 4, 6))
        for pw, ph in ((1, 6), (4, 1), (4, 5), (2, 1)):
            self.assertIsNone(vi_source_rows(self.geometry, 2, 3, pw, ph))

    def test_progressive_ntsc(self):
        cfg = (f"VI_GEOMETRY ctrl=515 width=320 h_start={0x006C02EC} "
               f"v_start={0x002501FF} x_scale=512 y_scale=1024")
        self.assertEqual(vi_source_rows(cfg, 320, 240, 640, 480), 237)
        self.assertEqual(vi_source_rows(cfg, 320, 240, 320, 237), 237)
        self.assertEqual(vi_source_rows(cfg, 320, 240, 320, 240), 240)


class DisplayControl(unittest.TestCase):
    def test_read_progressive_rows(self):
        from display_control import active_rows
        cfg = (f"VI_GEOMETRY ctrl=2 width=320 h_start={0x006C02EC} "
               f"v_start={0x002501FF} x_scale=512 y_scale=1024")
        for mode in (2, 3, 515):
            self.assertEqual(active_rows(cfg.replace("ctrl=2", f"ctrl={mode}"), 320, 240), 237)
        for bad in ("", cfg + "\n" + cfg, cfg.replace("ctrl=2", "ctrl=66"),
                    cfg.replace("1024", "1025"), cfg.replace("512", "256")):
            with self.assertRaises(ValueError):
                active_rows(bad, 320, 240)

    def test_even_lines_and_truncation(self):
        from display_control import differences
        frame = b"abc!def!ghi!jkl!"
        # Three source rows projected to eight lines, sampling lines 0, 2, 4, 6.
        ref = b"abcabcdefghi"
        self.assertEqual(differences(frame, ref, 1, 4, 3),
                         dict(native=3, even=0, pixels=4, active_rows=3))
        for i in range(len(ref)):
            changed = bytearray(ref)
            changed[i] ^= 1
            self.assertEqual(differences(frame, changed, 1, 4, 3)["even"], 1)
        with self.assertRaises(ValueError):
            differences(frame[:-1], ref, 1, 4, 3)


class DisplayInventory(unittest.TestCase):
    def test_size_exclusions(self):
        from display_control import size_mismatch
        t = dict(id="cropped", detection=dict(width=320, height=240))
        self.assertIsNone(size_mismatch(t, 320, 240))
        self.assertEqual(size_mismatch(t, 320, 237),
                         dict(id="cropped", reason="different dimensions",
                              capture=[320, 240], reference=[320, 237]))
