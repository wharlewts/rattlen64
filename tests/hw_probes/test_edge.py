"""Host-only regression checks. No new hardware or timing observations."""
import struct
import unittest

from check_edge import KERNEL, check_image, inputs
from edge import EXPECTED, GROUP


class EdgeTests(unittest.TestCase):
    def test_inventory_and_writes(self):
        self.assertEqual(GROUP, (1087, 1050, [1, 16, 16, 24, 24, 16, 24]))
        keys = [(cid, i) for cid, count in zip([1087, *range(1050, 1056)], GROUP[2])
                for i in range(count)]
        self.assertEqual(list(EXPECTED), keys)
        self.assertEqual(EXPECTED[1087, 0], 0xA00)
        ptr, stores = 0, []
        for (word,) in struct.iter_unpack('>I', KERNEL):
            if word >> 16 == 0x2484:
                ptr += word & 0xFFFF
            elif word >> 21 == 0xAC800000 >> 21:
                stores.append(ptr + (word & 0xFFFF))
        self.assertEqual(stores, list(range(0, len(keys) * 4, 4)))
        self.assertEqual(ptr, 121 * 4)

    def test_boundaries_and_modes(self):
        pairs = list(inputs())
        self.assertEqual(len(pairs), 12)
        for n, (width, funct, a, b) in enumerate(pairs):
            sign = 1 << (width - 1)
            fraction = 23 if width == 32 else 52
            minimum = 1 << fraction
            self.assertEqual(a // sign, n % 2)
            if funct == 0:
                self.assertEqual(a ^ b, sign)
                self.assertEqual((a % sign) >> fraction, (25, 26, 57, 58)[n // 2])
            else:
                self.assertEqual(a % sign, minimum)
                self.assertEqual(b + 1, 0x3F800000 if width == 32 else 0x3FF0000000000000)
            cid, stride = 1050 + n // 2, 1 + width // 32
            for mode in range(4):
                offset = (4 * (n % 2) + mode) * stride
                words = [EXPECTED[cid, offset + j] for j in range(stride)]
                bits = int.from_bytes(b''.join(w.to_bytes(4, 'big') for w in words[:-1]), 'big')
                tiny = funct == 2 or (n // 2) % 2 == 0
                negative = bool(a & sign) if funct == 2 else mode == 3
                outward = mode == (3 if negative else 2)
                self.assertEqual(bits % sign, minimum if tiny and outward else 0)
                self.assertEqual(bool(bits & sign), negative)
                self.assertEqual(words[-1], 0x01000800 | mode | (0x300C if tiny else 0))

    def test_linked_kernel_mutations(self):
        symbols = '80000690 <probe_edge>:\n800014f8 <probe_edge_end>:\n'
        image = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, image), 0x80000690)
        for i in range(0x1290, len(image), 4):
            image[i + 3] ^= 1
            with self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i + 3] ^= 1
        with self.assertRaises(ValueError):
            check_image(symbols.replace('14f8', '14fc'), image)
