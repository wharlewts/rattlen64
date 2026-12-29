"""Pin exception control flow and reject corruption of each returned word."""
import struct
import unittest

from check_exc import BASE, KERNEL, check_image
from exc import EXPECTED, GROUP, TRIALS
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


class ExceptionTests(unittest.TestCase):
    def test_controls(self):
        self.assertEqual(GROUP, (1200, 1201, [3] + [12]*10))
        self.assertEqual([r[0] for r in TRIALS[:4]], [1, 0, 0, 0])
        self.assertEqual([r[8:11] for r in TRIALS[:4]],
                         [[0, 1, 0], [1, 0, 0], [1, 1, 1024], [1, 1, 1024]])
        self.assertEqual([r[2] for r in TRIALS[4:8]], [16, 0x80000010, 32, 0x80000020])
        self.assertEqual([(r[1], r[11]) for r in TRIALS[8:]], [(2, 0xCAFE), (1, 0x5ABE)])

    def test_expected(self):
        steps, rows = decode("next_exc", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 123))
        for index in range(123):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_exc", 42, fixture(index))

    def test_epc_and_trampoline(self):
        for start in (0x7E8, 0xB14, 0xE40, 0x116C):
            pos = start - 0x690
            self.assertEqual(struct.unpack_from(">I", KERNEL, pos-4)[0], 0x408A6000)
            self.assertEqual(KERNEL[pos:pos+516], bytes(516))
            self.assertEqual(struct.unpack_from(">I", KERNEL, pos+516)[0], 0x400A6000)
        target, refill, general = struct.unpack_from(">III", KERNEL, 0x181C-0x690)
        self.assertEqual((target, refill, general), (0x0800060A, 0x341A0002, 0x341A0001))
        self.assertEqual((target & 0x03ffffff) << 2, 0x1828)

    def test_link_bounds_and_every_word(self):
        symbols = "80000690 <probe_exc>:\n80001970 <probe_exc_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("970", "974")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
