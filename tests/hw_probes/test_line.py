"""Check comparator, latch and acknowledgement mutations without a display."""
import struct
import unittest

from check_line import BASE, KERNEL, check_image
from line import EXPECTED
from run import decode
from test_run import session


def fixture(corrupt=None, timeout=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if corrupt is not None:
            rows[corrupt][4] ^= 1
            rows[corrupt][5] ^= 1
        if timeout is not None:
            del rows[1:]
            rows[0][4:8] = [0, 0, timeout, EXPECTED[1260, 0]]
    return session(replace)


class LineTests(unittest.TestCase):
    def test_latched_through_next_two_scanlines(self):
        steps, rows = decode("next_line", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 23))
        self.assertEqual([r[5] for r in rows], [
            0x4c4e3031, 1022, 0, 80, 0, 8, 80, 84, 8, 0, 84,
            160, 0, 8, 160, 164, 8, 0, 164, 0, 0, 0, 0,
        ])

    def test_failed_stages_and_bad_data(self):
        for stage in range(1, 10):
            with self.subTest(timeout=stage), self.assertRaises(ValueError):
                decode("next_line", 42, fixture(timeout=stage), discovery=True)
        for n in range(23):
            with self.subTest(row=n), self.assertRaises(ValueError):
                decode("next_line", 42, fixture(corrupt=n))

    def test_restore_on_timeout_and_store_targets(self):
        words = struct.unpack(">183I", KERNEL)
        self.assertEqual(words.count(0x3c0e0004), 8)
        self.assertEqual(words.count(0x15c0fffa), 8)
        branches = [i for i, w in enumerate(words) if w >> 16 == 0x1000]
        self.assertEqual(len(branches), 8)
        for i in branches:
            self.assertEqual(i+1+(words[i] & 0xffff), words.index(0x13200003))
        writes = [w & 0xffff for w in words if w >> 21 == 0xad000000 >> 21]
        self.assertEqual(writes, [28, 24, 12, 16, 12, 16, 12, 16, 24, 28, 12, 16])

    def test_link_bounds_and_every_word(self):
        symbols = "80000690 <probe_line>:\n8000096c <probe_line_end>:\n"
        image = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, image), BASE)
        for i in range(0x1290, len(image), 4):
            image[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("96c", "968")):
            with self.assertRaises(ValueError):
                check_image(bad, image)
