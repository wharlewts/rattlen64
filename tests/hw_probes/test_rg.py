"""Paired regression controls with synthetic N64P records and valid CRCs."""
import unittest

from check_rg import KERNEL, check_image
from run import REGRESSION, decode
from test_run import session


def regression(change=None):
    def replace(rows):
        words = [(cid, i, w) for cid, values in REGRESSION.items() for i, w in enumerate(values)]
        rows[:] = [[seq, cid, i, 0, w, w, 0, 0, 42] for seq, (cid, i, w) in enumerate(words, 1)]
        if change:
            change(rows)
    return session(replace)


class RegressionTests(unittest.TestCase):
    def test_records(self):
        steps, rows = decode('next_rg', 42, regression())
        self.assertEqual((steps, len(rows)), (100, 22))
        self.assertEqual([r[5] for r in rows[1:5]], [1, 3, 1, 2])

    def test_every_word_checked_even_when_guest_agrees(self):
        for n in range(22):
            def corrupt(rows):
                rows[n][4] ^= 1
                rows[n][5] ^= 1
            with self.subTest(record=n), self.assertRaises(ValueError):
                decode('next_rg', 42, regression(corrupt))

    def test_auxiliary_corruption(self):
        for index in (6, 7):
            with self.assertRaises(ValueError):
                decode('next_rg', 42, regression(lambda rows: rows[0].__setitem__(index, 1)))

    def test_words_and_bounds(self):
        symbols = '80000400 <probe_rg>:\n8000055c <probe_rg_end>:\n'
        rom = bytearray(0x1000) + KERNEL
        self.assertEqual(check_image(symbols, rom), 0x80000400)
        for i in range(0x1000, len(rom), 4):
            rom[i + 3] ^= 1
            with self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i + 3] ^= 1
        with self.assertRaises(ValueError):
            check_image(symbols.replace('55c', '558'), rom)
