"""Verify occupancy, zero-length hypotheses, recovery and machine words."""
import unittest

from check_zero import BASE, KERNEL, check_image
from zero import EXPECTED, GROUP, LENGTHS, unpack
from run import decode
from test_run import session


def fixture(bad=None):
    def replace(rows):
        rows[:] = [[seq, cid, index, 0, word, word, 0, 0, 42]
                   for seq, ((cid, index), word) in enumerate(EXPECTED.items(), 1)]
        if bad is not None:
            rows[bad][4] ^= 1
            rows[bad][5] ^= 1
    return session(replace)


class ZeroTests(unittest.TestCase):
    def test_all_lengths_and_depths(self):
        self.assertEqual(GROUP, (2250, 2251, [4]*31))
        self.assertEqual(LENGTHS, (0, 1, 2, 3, 4, 5, 6, 7, 8, 16))
        steps, rows = decode("next_zero", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 124))
        self.assertEqual([r[5] for r in rows[:4]], [0x5A455231, 0, 0, 0])
        for cid in range(2251, 2281):
            depth, j = divmod(cid - 2251, 10)
            size = [0]*8 + [8, 16]
            length = size[j]
            values = [r[5] for r in rows if r[1] == cid]
            a, b, c, d = [unpack(word) for word in values]
            self.assertEqual(a['full'], 0x80000001 if depth == 2 else 0)
            self.assertEqual(a['busy'], depth > 0)
            self.assertFalse(a['irq'])
            self.assertEqual(b['irq'], depth == 0 and j >= 8)
            self.assertEqual(b['full'], 0x80000001 if depth + int(j >= 8) >= 2 else 0)
            self.assertEqual(b['length_capped_at_32'], 32 if depth else length)
            self.assertEqual(c['full'], 0)
            self.assertEqual(c['irq'], bool(b['full']))
            active = 32 if depth == 1 and j < 8 else length
            self.assertEqual(c['length_capped_at_32'], active)
            self.assertEqual(c['busy'], active > 0)
            self.assertFalse(d['irq_after_ack'])
            self.assertEqual(values[3], 0)

    def test_reject_false_success_and_bad_counts(self):
        for index in range(124):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_zero", 42, fixture(index))

    def test_reject_bad_symbols_and_every_changed_word(self):
        symbols = "80000690 <probe_zero>:\n800008e8 <probe_zero_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("8e8", "8ec")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
