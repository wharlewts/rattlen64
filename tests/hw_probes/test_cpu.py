"""Offline checks for next_cpu expectations and the complete measurement kernel."""
from itertools import accumulate
import struct
import unittest

from check_cpu import KERNEL, check_image
from cpu import EXPECTED, GROUP, WORDS


class CpuManualTests(unittest.TestCase):
    def test_inventory(self):
        control, first, counts = GROUP
        self.assertEqual((control, first), (1122, 1140))
        self.assertEqual(list(accumulate(counts)), [1, 5, 9, 16, 20, 23, 27, 31, 35, 41, 45])
        keys = [(cid, i) for cid, n in zip([1122, *range(1140, 1150)], counts) for i in range(n)]
        self.assertEqual(list(EXPECTED), keys)

    def test_documented_fields(self):
        self.assertEqual(WORDS[1140], [31, 31, 31, 0])
        self.assertEqual([x ^ y for x, y in zip(WORDS[1141][:2], WORDS[1141][2:])], [32, 32])
        self.assertEqual(WORDS[1142], [0, 0x6000, 0x1E000, 0x7E000, 0x1FE000, 0x7FE000, 0x1FFE000])
        self.assertEqual(WORDS[1143], [0, 85, 170, 255])
        self.assertEqual(WORDS[1144], [0x0ABCDEC0, 0, 0])
        self.assertEqual(WORDS[1145], [0x55555555, 0xAAAAAAAA, 0xFFFFFFFF, 0])
        self.assertEqual(WORDS[1146], [0, 0x8000, 0x400, 0])
        self.assertEqual(WORDS[1149], [0x100, 0x200, 0x300, 0])

    def test_ll_sc(self):
        for cid, offset in ((1147, 12), (1148, 24)):
            words = WORDS[cid]
            count = (len(words) - 2) // 2
            self.assertEqual(words[count], 1)
            self.assertEqual(words[-1], (0x246800 + offset) // 16)
            before = struct.pack(f'>{count}I', *words[:count])
            after = struct.pack(f'>{count}I', *words[count+1:-1])
            self.assertEqual(int.from_bytes(before, 'big') + 1, int.from_bytes(after, 'big'))

    def test_all_emitted_words(self):
        symbols = '80000690 <probe_cpu>:\n80000ce8 <probe_cpu_end>:\n'
        image = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, image), 0x80000690)
        self.assertEqual(struct.unpack('>406I', KERNEL).count(0x24840004), 45)
        for i in range(0x1290, len(image), 4):
            image[i] ^= 1
            with self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i] ^= 1
        with self.assertRaises(ValueError):
            check_image(symbols.replace('ce8', 'ce4'), image)
