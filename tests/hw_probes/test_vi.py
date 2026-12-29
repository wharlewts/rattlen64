"""Synthetic record and machine-word checks for next_vi."""
import unittest

from check_vi import KERNEL, check_image
from run import decode
from test_run import session
from vi import EXPECTED, GROUP


def fixture(change=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if change:
            change(rows)
    return session(replace)


class VIProbeTests(unittest.TestCase):
    def test_records(self):
        self.assertEqual(GROUP, (1086, 1040, [1, 3, 3, 4, 3, 3, 4, 2, 3, 1, 1]))
        steps, rows = decode('next_vi', 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 28))
        self.assertEqual([r[5] for r in rows[17:23]], [0x369a, 0x48cd, 0x1357, 0x2468, 0x369a, 0x48cd])
        self.assertEqual([r[5] for r in rows[-5:]], [0, 0, 0, 2, 0])

    def test_guest_agreement_is_insufficient(self):
        for index in range(28):
            def corrupt(rows):
                rows[index][4] ^= 1
                rows[index][5] ^= 1
            with self.subTest(index=index), self.assertRaises(ValueError):
                decode('next_vi', 42, fixture(corrupt))

    def test_metadata(self):
        for field in (6, 7):
            with self.assertRaises(ValueError):
                decode('next_vi', 42, fixture(lambda rows: rows[-1].__setitem__(field, 1)))

    def test_kernel(self):
        symbols = '80000690 <probe_vi>:\n80000868 <probe_vi_end>:\n'
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(len(KERNEL), 4*118)
        self.assertEqual(check_image(symbols, rom), 0x80000690)
        for i in range(0x1290, len(rom), 4):
            rom[i+3] ^= 1
            with self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i+3] ^= 1
        for bad in (symbols*2, symbols.replace('868', '864'), symbols.replace('690', '694')):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
