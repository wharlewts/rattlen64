"""Host checks for exact COP1 snapshots and the emitted instruction stream."""
import struct
import unittest

from check_fp import KERNEL, check_image
from fp import EXPECTED, GROUP, WORDS


class FloatingPointProbeTests(unittest.TestCase):
    def test_inventory_and_explicit_zeroes(self):
        self.assertEqual(GROUP, (1084, 1024, [1, 6, 6, 4, 5, 12, 5]))
        keys = [(cid, i) for cid, count in zip([1084, *range(1024, 1030)], GROUP[2])
                for i in range(count)]
        self.assertEqual(list(EXPECTED), keys)
        self.assertEqual({key for key, value in EXPECTED.items() if value == 0}, {
            (1024, 5), (1025, 2), (1026, 1), (1026, 3), (1027, 1),
            (1028, 11), (1029, 0), (1029, 2), (1029, 4),
        })

    def test_exact_values(self):
        # Encode nonzero dyadics n * 2**power with integer operations.
        def bits(n, power=0, mantissa=23, exponent=8):
            leading = abs(n).bit_length() - 1
            biased = leading + power + (1 << (exponent - 1)) - 1
            fraction = (abs(n) - (1 << leading)) << (mantissa - leading)
            return ((n < 0) << (mantissa + exponent)) | (biased << mantissa) | fraction

        self.assertEqual(WORDS[1024], [bits(7, -1), bits(-1, -1), bits(3), bits(3, -2), bits(2), 0])
        double = bits(-7, 0, 52, 11)
        hi = bits(3, -1, 52, 11) >> 32
        self.assertEqual(WORDS[1025], [bits(-7), double >> 32, double & 0xFFFFFFFF,
                                       (-7) & 0xFFFFFFFF, hi, bits(3, -1)])
        self.assertEqual(WORDS[1026], [bit << 23 for bit in (1, 0, 1, 0)])
        self.assertEqual(WORDS[1027], [sign << 31 for sign in (1, 0, 1, 1, 1)])

    def test_rounding_and_flag_lifetime(self):
        for mode, rounded in enumerate((2, 2, 3, 2)):
            self.assertEqual(EXPECTED[1028, 2 * mode], rounded)
            self.assertEqual(EXPECTED[1028, 2 * mode + 1], (1 << 12) | (1 << 2) | mode)
        self.assertEqual(WORDS[1028][8:], [0x7F800000, (1 << 15) | (1 << 5), 1 << 5, 0])
        self.assertEqual(WORDS[1029], [0, 0x70001234, 0, (1 << 9) | (1 << 8), 0])

    def test_stores_and_kernel_corruption(self):
        words = struct.unpack('>197I', KERNEL)
        offsets = [w & 0xFFFF for w in words if w >> 21 == 0xAC800000 >> 21]
        self.assertEqual(offsets, list(range(0, 39 * 4, 4)))
        symbols = '80000690 <probe_fp>:\n800009a4 <probe_fp_end>:\n'
        image = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, image), 0x80000690)
        for i in range(0x1290, len(image), 4):
            image[i] ^= 1
            with self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i] ^= 1
        with self.assertRaises(ValueError):
            check_image(symbols.replace('9a4', '9a8'), image)
