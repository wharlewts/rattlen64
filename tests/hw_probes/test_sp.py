"""Independent transport, memory, interrupt and linked-image checks."""
import struct
import unittest

from check_sp import KERNEL, check_image, poll
from run import decode
from sp import GROUP, EXPECTED
from test_run import session


def fixture(change=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if change:
            change(rows)
    return session(replace)


class SPProbeTests(unittest.TestCase):
    def test_transfer_and_interrupts(self):
        self.assertEqual(GROUP, (1085, 1030, [1, 3, 5, 9, 3, 3, 3, 3, 4, 4, 4]))
        steps, rows = decode('next_sp', 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 42))
        words = [row[5] for row in rows]
        self.assertEqual(words[4:8], [0x1357, 0x2468, 0x369a, 0x48bc])
        self.assertEqual(words[9:17], [0x7777, *words[4:6], 0x7777, 0x7777, *words[6:8], 0x7777])
        self.assertEqual(words[18:24], [words[4]+7, 3, 0, 0x2469+7, 0x43, 1])
        self.assertEqual(words[34:], [0x250088, 0x21, 32, 1024, 1, 0, 0, 0])

    def test_corrupt_agreeing_guest(self):
        for n in range(42):
            def corrupt(rows):
                rows[n][4] ^= 1
                rows[n][5] ^= 1
            with self.subTest(record=n), self.assertRaises(ValueError):
                decode('next_sp', 42, fixture(corrupt))

    def test_metadata_and_timeout(self):
        for field in (6, 7):
            with self.assertRaises(ValueError):
                decode('next_sp', 42, fixture(lambda rows: rows[24].__setitem__(field, 1)))
        for code in range(1, 8):
            self.assertEqual(KERNEL.count(struct.pack('>10I', *poll(code))), 1)
            with self.assertRaises(ValueError):
                decode('next_sp', 42, fixture(lambda rows: rows[0].__setitem__(5, code)))

    def test_every_instruction_and_bounds(self):
        symbols = '80000690 <probe_sp>:\n80000b34 <probe_sp_end>:\n'
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), 0x80000690)
        for offset in range(0x1290, len(rom), 4):
            rom[offset+3] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[offset+3] ^= 1
        for bad in ('', symbols*2, symbols.replace('b34', 'b30'),
                    symbols.replace('690', '694').replace('b34', 'b38')):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
        with self.assertRaises(ValueError):
            check_image(symbols, rom[:-1])
