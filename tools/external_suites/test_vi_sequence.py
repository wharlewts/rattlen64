"""Synthetic fixtures for phase-specific capture checks."""
import unittest

from vi_sequence import WIDTH, HEIGHT, check_capture, expand16, interrupt_image, rgb


class VideoSequence(unittest.TestCase):
    def test_all_5551_inputs(self):
        words = range(65536)
        expanded = expand16(b"".join(i.to_bytes(2, "big") for i in words))
        expected = bytearray()
        for word in words:
            for shift in (11, 6, 1):
                v = word // 2**shift % 32
                expected.append(8*v + v//4)
            expected.append(word % 2 * 255)
        self.assertEqual(expanded, expected)

    def test_counter_draw_does_not_touch_background(self):
        font = b"".join(bytes([i, 0, 1, 255])*64 for i in range(128))
        background = bytes([127]) * (WIDTH*HEIGHT*3)
        frame = interrupt_image(background, font, 0xAB1234EF)
        expected = bytearray(background)
        row = rgb(b"".join(bytes([v, 0, 1, 255])*8 for v in b"AB1234EF"))
        for y in range(40, 48):
            start = (WIDTH*y + 200)*3
            expected[start:start+len(row)] = row
        self.assertEqual(frame, expected)

    def test_phase_origin_and_completion(self):
        out = ("RATTLEN64_PIPELINE enabled\n"
               "VI_DIAGNOSTIC requested=2 actual=2 rgba=true\n"
               "ROM_RESULT boot_pc=0x80001000 final_pc=0xFFFFFFFF80000000 steps=50 halt=vi_field "
               "vi_origin=0x00100280 vi_width=320 fb_phys=0x100280 fb_nonbg=0 r30=0x0000000000000000\n")
        frame = bytes(WIDTH*HEIGHT*4)
        self.assertEqual(check_capture(out, frame, 2, 640), 50)
        for bad in ("", out+out, out.replace("actual=2", "actual=3"),
                    out.replace("vi_field", "budget"), out.replace("steps=50", "steps=0"),
                    out.replace("100280", "100000"), out.replace("enabled", "disabled")):
            with self.assertRaises(ValueError):
                check_capture(bad, frame, 2, 640)
        with self.assertRaises(ValueError):
            check_capture(out, frame[:-1], 2, 640)
