"""Synthetic PI records, word and cartridge-source mutation checks."""
import struct
import unittest

from check_pi import KERNEL, check_image, check_sentinel
from pi import GROUP, EXPECTED, SENTINEL
from run import decode
from test_run import session


def fixture(change=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if change:
            change(rows)
    return session(replace)


class PITests(unittest.TestCase):
    def test_controls(self):
        self.assertEqual(GROUP, (1123, 1150, [1] + [2, 4, 2, 8, 2]*2))
        steps, rows = decode('next_pi', 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 37))
        for first, seed in ((1150, 0x4100), (1155, 0x6200)):
            values = [r[5] for r in rows if first <= r[1] < first+5]
            self.assertEqual(values, [0, 0, *range(seed+2, seed+6), 0, 16,
                                      seed, seed+1, *SENTINEL, seed+6, seed+7, 0, 0])

    def test_expected_and_metadata(self):
        for n in range(37):
            def corrupt(rows):
                rows[n][4] ^= 1
                rows[n][5] ^= 1
            with self.subTest(record=n), self.assertRaises(ValueError):
                decode('next_pi', 42, fixture(corrupt))
        for field in (6, 7):
            with self.assertRaises(ValueError):
                decode('next_pi', 42, fixture(lambda rows: rows[9].__setitem__(field, 1)))

    def test_dma_direction_and_poll_bounds(self):
        words = struct.unpack('>227I', KERNEL)
        stores = [w & 0xffff for w in words if w >> 21 == 0xAD000000 >> 21]
        self.assertEqual(stores, [16, 0, 4, 12, 16]*2)
        self.assertEqual(words.count(0x340D1000), 7)
        self.assertEqual(words.count(0x15A0FFF7), 6)
        self.assertEqual(words.count(0x15A0FFFB), 1)

    def test_source_bytes(self):
        rom = bytearray(0x10000) + struct.pack('>4I', *SENTINEL)
        check_sentinel(rom)
        with self.assertRaises(ValueError):
            check_sentinel(rom[:-1])
        for i in range(16):
            rom[0x10000+i] ^= 1
            with self.subTest(byte=i), self.assertRaises(ValueError):
                check_sentinel(rom)
            rom[0x10000+i] ^= 1

    def test_link_bounds_and_words(self):
        symbols = '80000690 <probe_pi>:\n80000a1c <probe_pi_end>:\n'
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), 0x80000690)
        for i in range(0x1290, len(rom), 4):
            rom[i+3] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i+3] ^= 1
        for bad in ('', symbols*2, symbols.replace('690', '694'), symbols.replace('a1c', 'a18')):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
