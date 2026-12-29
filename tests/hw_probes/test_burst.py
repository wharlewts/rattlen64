"""Validate PI boundary records, source, guard and instruction coverage."""
import struct
import unittest

from burst import EXPECTED, SOURCE, TRIALS
from check_burst import BASE, KERNEL, check_image
from run import decode
from test_run import session


def fixture(changed=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if changed is not None:
            rows[changed][4] ^= 1
            rows[changed][5] ^= 1
    return session(replace)


class BurstTests(unittest.TestCase):
    def test_all_records(self):
        steps, rows = decode("next_burst", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 121))
        for i in range(121):
            with self.subTest(record=i), self.assertRaises(ValueError):
                decode("next_burst", 42, fixture(i))

    def test_windows(self):
        for cid, (base, dest, source, length, _) in enumerate(TRIALS, 1230):
            self.assertEqual(base & 7, 0)
            self.assertLessEqual(source + ((length+1) & ~1), len(SOURCE))
            self.assertEqual((base+dest) >> 11 != (base+dest+length-1) >> 11, cid >= 1236)
            self.assertEqual([EXPECTED[cid, i] for i in (0, 1, 11)], [0, 16, 0])
            self.assertEqual([EXPECTED[cid, i] for i in (2, 8, 9, 10)], [0xA5A5A5A5]*4)
        self.assertEqual(struct.pack(">4I", *(EXPECTED[1236, i] for i in range(3, 7))), SOURCE)

    def test_pi_register_writes_and_poll_bounds(self):
        words = struct.unpack(">967I", KERNEL)
        writes = [w & 0xFFFF for w in words if w >> 21 == 0xAD000000 >> 21]
        self.assertEqual(writes, [16, 0, 4, 12, 16]*10)
        self.assertEqual(words.count(0x340D1000), 31)
        self.assertEqual(words.count(0x15A0FFF7), 30)
        self.assertEqual(words.count(0x15A0FFFB), 1)

    def test_instructions_and_source(self):
        symbols = "80000690 <probe_burst>:\n800015ac <probe_burst_end>:\n"
        image = bytearray(0x10000) + SOURCE
        image[0x1290:0x1290+len(KERNEL)] = KERNEL
        self.assertEqual(check_image(symbols, image), BASE)
        for i in (*range(0x1290, 0x1290+len(KERNEL), 4), *range(0x10000, len(image))):
            image[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i] ^= 1
        with self.assertRaises(ValueError):
            check_image(symbols, image[:-1])
