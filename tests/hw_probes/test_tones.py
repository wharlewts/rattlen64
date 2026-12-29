"""Guard stereo signal synthesis and all AI predictions independently."""
import struct
import unittest

from check_tones import BASE, KERNEL, check_image
from run import decode
from test_run import session
from tones import EXPECTED, GROUP


def fixture(bad=None):
    def replace(rows):
        rows[:] = [[seq, cid, index, 0, word, word, 0, 0, 42]
                   for seq, ((cid, index), word) in enumerate(EXPECTED.items(), 1)]
        if bad is not None:
            rows[bad][4] ^= 1
            rows[bad][5] ^= 1
    return session(replace)


class ToneTests(unittest.TestCase):
    def test_stereo_levels_and_periods(self):
        # Read the actual integer immediates for each square wave.
        for index, periods in enumerate((8, 16, 32)):
            start = 16 + index * 37 * 4
            ops = struct.unpack_from(">37I", KERNEL, start)
            positive = (ops[0] & 65535) << 16 | (ops[1] & 65535)
            change = (ops[2] & 65535) << 16 | (ops[3] & 65535)
            self.assertEqual(struct.unpack(">hh", positive.to_bytes(4, "big")), (8192, 8192))
            negative = positive ^ change
            self.assertEqual(struct.unpack(">hh", negative.to_bytes(4, "big")), (-8192, -8192))
            self.assertEqual(ops[4] & 65535, periods)
            for i in (6, 12, 25):
                self.assertEqual((ops[i] & 65535) * periods * 2, 512)

    def test_equal_lengths_reverse_address_order(self):
        self.assertEqual(GROUP, (1610, 1611, [10] + [16]*4))
        steps, rows = decode("next_tones", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 74))
        for pc in (0x9A8, 0x9CC, 0x9EC):
            self.assertEqual(struct.unpack_from(">I", KERNEL, pc-0x690)[0], 0x340B0800)
        a, b = 0x2A0800, 0x2A1000
        for cid, slots in enumerate(([a, 0], [b, 0], [a, b], [b, a]), 1611):
            words = [r[5] for r in rows if r[1] == cid]
            busy, full = 0x40000000, 0xC0000001
            self.assertEqual(words[:8], [busy, 0, 0, busy, 4, full, full, 0])
            self.assertEqual(words[8:], [busy, 1, 4, 0, 0, 0] + slots)

    def test_reject_wrong_result_even_if_guest_agrees(self):
        for index in range(74):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_tones", 42, fixture(index))

    def test_reject_bad_symbols_and_every_changed_word(self):
        symbols = "80000690 <probe_tones>:\n80000ae4 <probe_tones_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("ae4", "ae8")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
