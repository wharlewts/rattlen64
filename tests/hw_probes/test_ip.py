"""Synthetic SP mask sweep records and exhaustive emitted-word controls."""
import struct
import unittest

from check_ip import BASE, KERNEL, STORES, check_image
from check_sp import KERNEL as ORIGINAL
from ip import EXPECTED, GAPS, GROUP
from run import decode, decode_block
from test_run import session


def fixture(change=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if change:
            change(rows)
    return session(replace)


class IPTests(unittest.TestCase):
    def test_controls(self):
        self.assertEqual(GROUP, (1120, 1100, [1] + [13]*8))
        steps, rows = decode('next_ip', 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 105))
        for cid in range(1100, 1108):
            self.assertEqual([r[5] for r in rows if r[1] == cid],
                             [0, 0, 1, 1, 1024, 0, 1, 0, 0, 1024, 0, 0, 0])

    def test_expected_and_metadata(self):
        for n in range(105):
            def corrupt(rows):
                rows[n][4] ^= 1
                rows[n][5] ^= 1
            with self.subTest(record=n), self.assertRaises(ValueError):
                decode('next_ip', 42, fixture(corrupt))
        for field in (6, 7):
            with self.assertRaises(ValueError):
                decode('next_ip', 42, fixture(lambda rows: rows[32].__setitem__(field, 1)))

    def test_discovery_retains_changed_ip2_and_following_rows(self):
        def change(rows):
            for row in rows:
                row[6:8] = row[4:6]
                row[4:6] = [0, 0]
            rows[32][6] = 0x400
        log = fixture(change)
        blob = bytes.fromhex(''.join(line[5:] for line in log.decode().splitlines() if line.startswith('N64P ')))
        rows = decode_block('next_ip', 42, blob, 0, discovery=True)
        self.assertEqual(len(rows), 105)
        self.assertEqual(rows[32][1:], (1102, 5, 0, 0, 0, 1024, 0))
        self.assertEqual(rows[33][6:8], (1, 1))
        with self.assertRaises(ValueError):
            decode('next_ip', 42, log, discovery=True)

    def test_instruction_spacing(self):
        self.assertEqual(GAPS, (0, 1, 2, 3, 4, 8, 16, 32))
        start, end = 0x800009F8 - BASE, 0x80000A50 - BASE
        self.assertEqual(KERNEL[start:end], ORIGINAL[start:end])
        self.assertEqual(len(KERNEL[start:end]), 22*4)
        for gap, pc in zip(GAPS, STORES, strict=True):
            self.assertEqual(pc % 32, 8)
            words = struct.unpack_from(f'>{gap+2}I', KERNEL, 0x80000000 + pc - BASE)
            self.assertEqual(words, (0xAD8F000C,) + (0,)*gap + (0x40186800,))

    def test_link_bounds_and_words(self):
        symbols = '80000690 <probe_ip>:\n8000131c <probe_ip_end>:\n'
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), 0x80000690)
        for i in range(0x1290, len(rom), 4):
            rom[i+3] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i+3] ^= 1
        for bad in ('', symbols*2, symbols.replace('690', '694'), symbols.replace('31c', '318')):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
