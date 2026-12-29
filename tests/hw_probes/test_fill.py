"""Mutations and independent golden pixel checks for the guarded fill pair."""
import struct
import unittest

from check_fill import KERNEL, check_image
from fill import EXPECTED
from run import decode
from test_run import session


def fixture(change=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if change is not None:
            # Even matching guest prediction and observation must disagree
            # with the independent host expectation for a changed result.
            rows[change][4] ^= 1
            rows[change][5] ^= 1
    return session(replace)


class FillTests(unittest.TestCase):
    def test_pixels_and_controls(self):
        steps, rows = decode("next_fill", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 123))
        for source in (0, 1):
            for fmt, size in enumerate((16, 32)):
                first = 1170 + source*4 + fmt*2
                self.assertEqual([r[5] for r in rows if r[1] == first],
                                 [0, source+2, 0, 32, source, 0])
                actual = [r[5] for r in rows if r[1] == first+1]
                expected = list(range(0x6000, 0x6000+size))
                if fmt:
                    expected[8:12] = expected[16:20] = [0x12ab34ff]*4
                else:
                    expected[6:8] = expected[10:12] = [0xf80107c1]*2
                self.assertEqual(actual, expected)
        self.assertEqual([r[5] for r in rows[-2:]], [4, 0])

    def test_every_result(self):
        for n in range(123):
            with self.subTest(row=n), self.assertRaises(ValueError):
                decode("next_fill", 42, fixture(n))

    def test_poll_bounds_and_triggers(self):
        words = struct.unpack(">863I", KERNEL)
        self.assertEqual(words.count(0x340e1000), 14)
        self.assertEqual(words.count(0x15c0fffa), 14)
        self.assertEqual(words.count(0xad0d0004), 4)
        self.assertEqual(words.count(0x340d0004), 4)
        self.assertEqual(words.count(0xad390000), 5)

    def test_link_and_machine_words(self):
        symbols = "80000690 <probe_fill>:\n8000140c <probe_fill_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), 0x80000690)
        for offset in range(0x1290, len(rom), 4):
            rom[offset+3] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[offset+3] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("140c", "1408")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
