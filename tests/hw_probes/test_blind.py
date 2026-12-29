"""Blinded AI holdout coverage, disclosure guard and mutation checks."""
import struct
import unittest

from blind import EXPECTED, GROUP
from check_blind import BASE, KERNEL, check_image
from check_tones import KERNEL as TONES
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


class BlindTests(unittest.TestCase):
    def test_trial_words_do_not_disclose_order(self):
        self.assertEqual(GROUP, (2000, 2001, [10] + [16]*6))
        steps, rows = decode("next_blind", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 106))
        busy, full = 0x40000000, 0xC0000001
        for cid in range(2001, 2007):
            words = [r[5] for r in rows if r[1] == cid]
            self.assertEqual(words[:8], [busy, 0, 0, busy, 4, full, full, 0])
            self.assertEqual(words[8:], [busy, 1, 4, 0, 0, 0, 1, 1])

    def test_balanced_controls_and_constant_lengths(self):
        self.assertEqual(KERNEL[:0x8BC-0x690], TONES[:0x8BC-0x690])
        for pc in (0x9AC, 0x9D0, 0x9F0):
            self.assertEqual(struct.unpack_from(">I", KERNEL, pc-0x690)[0], 0x340B0800)
        bits = struct.unpack_from(">H", KERNEL, 0x916-0x690)[0]
        self.assertEqual(bits >> 12, 8)
        order = [(bits >> (2*i)) & 3 for i in range(6)]
        self.assertEqual(sorted(order), [0, 1, 2, 2, 3, 3])
        for block in (order[:3], order[3:]):
            self.assertTrue({2, 3} <= set(block))
        self.assertTrue(all(a != b for a, b in zip(order, order[1:])))

    def test_reject_wrong_result_even_if_guest_agrees(self):
        for index in range(106):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_blind", 42, fixture(index))

    def test_reject_bad_symbols_and_every_changed_word(self):
        symbols = "80000690 <probe_blind>:\n80000b24 <probe_blind_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("b24", "b28")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
