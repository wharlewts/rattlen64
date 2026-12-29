"""Concurrent MI controls, mutation checks and bounded delivery windows."""
import struct
import unittest

from check_multi import BASE, KERNEL, check_image
from multi import EXPECTED, GROUP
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


class MultiTests(unittest.TestCase):
    def test_pending_and_delivery(self):
        self.assertEqual(GROUP, (1600, 1601, [3] + [24]*5))
        steps, rows = decode("next_multi", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 123))
        states = ((32, 0, 0, 0), (1, 0, 0, 0), (32, 0, 1, 0),
                  (32, 0, 1, 1), (32, 32, 32, 32))
        for cid, pending in enumerate(states, 1601):
            words = [r[5] for r in rows if r[1] == cid]
            self.assertEqual(words[:4], [0, 33, 33, 0x400])
            self.assertEqual(words[4], 2 if pending[-1] else 1)
            self.assertEqual(words[5:9], [0x400, 0x403, 1, 33])
            self.assertEqual(words[9:17:2], list(pending))
            self.assertEqual(words[10:17:2], [0x400 if b else 0 for b in pending])
            second = [0x400, 0x403, 1, pending[-1]] if pending[-1] else [0]*4
            self.assertEqual(words[17:], second + [0x401, 0, 0])

    def test_reject_wrong_result_even_if_guest_agrees(self):
        for index in range(123):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_multi", 42, fixture(index))

    def test_epc_windows(self):
        windows = (0x7FC, 0xA00, 0xC04)
        for index, start in enumerate(windows):
            self.assertEqual(struct.unpack_from(">H", KERNEL, 0x6FA-0x690 + 8*index)[0], start)
            pos = start - 0x690
            self.assertEqual(KERNEL[pos:pos+516], bytes(516))
        self.assertEqual(struct.unpack_from(">I", KERNEL, 0x7F8-0x690)[0], 0x408A6000)
        self.assertEqual(struct.unpack_from(">I", KERNEL, 0xE08-0x690)[0], 0x400A6000)

    def test_reject_bad_symbols_and_every_changed_word(self):
        symbols = "80000690 <probe_multi>:\n8000128c <probe_multi_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("28c", "290")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
