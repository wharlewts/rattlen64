"""Verify occupancy, paused-length hypotheses, recovery and machine words."""
import unittest

from check_paused import BASE, KERNEL, check_image
from paused import EXPECTED, GROUP, LENGTHS, unpack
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


class PausedTests(unittest.TestCase):
    def test_all_lengths_and_depths(self):
        self.assertEqual(GROUP, (2400, 2401, [4] + [6]*18))
        self.assertEqual(LENGTHS, (0, 1, 7, 8, 16, 64))
        steps, rows = decode("next_paused", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 112))
        self.assertEqual([r[5] for r in rows[:4]], [0x50415531, 0, 0, 0])
        for cid in range(2401, 2419):
            depth, j = divmod(cid - 2401, 6)
            size = [0, 0, 0, 8, 16, 64][j]
            values = [r[5] for r in rows if r[1] == cid]
            initial, written, held, enabled, promoted, idle = map(unpack, values)
            self.assertEqual(initial['full'], 0x80000001 if depth == 2 else 0)
            self.assertEqual(initial['busy'], depth > 0)
            self.assertEqual(initial['irq'], depth > 0)
            self.assertEqual(written, held)
            self.assertEqual(written['irq'], depth == 0)
            self.assertEqual(written['length'], 256 if depth else size)
            self.assertEqual(enabled, dict(held, irq=False))
            self.assertEqual(enabled['full'], 0x80000001 if depth > 0 else 0)
            self.assertEqual(promoted['full'], 0)
            self.assertEqual(promoted['irq'], depth > 0)
            active = size
            self.assertEqual(promoted['length'], active)
            self.assertEqual(promoted['busy'], active > 0)
            self.assertFalse(idle['irq_after_ack'])
            self.assertEqual(values[5], 0)

    def test_reject_false_success_and_bad_counts(self):
        for index in range(112):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_paused", 42, fixture(index))

    def test_reject_bad_symbols_and_every_changed_word(self):
        symbols = "80000690 <probe_paused>:\n80000938 <probe_paused_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("938", "93c")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
