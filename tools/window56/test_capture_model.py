"""Synthetic controls that need neither a console nor any ROM assets."""

import unittest
from bisect import bisect_right

from capture_model import H, W, compare, quantize


class CaptureModelTests(unittest.TestCase):
    def test_all_channel_numerators(self):
        # Independently enumerate binary16 encodings from +0 through 1.
        # Each integer unit represents 2^-24, the smallest subnormal.
        codes = []
        for encoded in range(0x3C01):
            exponent, fraction = divmod(encoded, 1024)
            units = (1024 + fraction) << (exponent - 1) if exponent else fraction
            codes.append(units)
        for n in range(255 * 256 + 1):
            scaled = (n << 24) // (255 * 256)
            nearest_below = codes[bisect_right(codes, scaled) - 1]
            expected = (nearest_below * 255 + (1 << 23)) >> 24
            self.assertEqual(quantize(n), expected, n)

    def test_bounds(self):
        for n in (-1, 255 * 256 + 1):
            with self.assertRaises(ValueError):
                quantize(n)
        with self.assertRaises(ValueError):
            compare(b"", b"")

    def test_blend_threshold_and_bottom_clamp(self):
        # A low-contrast red step distinguishes truncation from rounding.
        frame = bytearray(W * H * 4)
        target = bytearray(W * H * 3)
        for y in range(H):
            ix = W * y
            red = 229 if y <= 128 else 112
            green = 255 if y in (128, H - 1) else 0
            frame[4 * ix : 4 * ix + 2] = bytes((red, green))
            target[3 * ix : 3 * ix + 2] = bytes(
                (
                    228 if y == 128 else red,
                    {128: 254, H - 2: 1, H - 1: 255}.get(y, 0),
                )
            )
        results = compare(frame, target)
        self.assertEqual(results["both"], {"pixels": 0, "channels": 0})
        self.assertEqual(results["blend_only"]["channels"], 1)
        self.assertEqual(results["native"]["channels"], 3)
        self.assertGreater(results["uniform"]["pixels"], 0)
        self.assertGreater(results["reverse"]["pixels"], 0)


if __name__ == "__main__":
    unittest.main()
