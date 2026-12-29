"""Check address-only and zero-length AI intervention controls."""
import struct
import unittest

from check_latch import BASE, KERNEL, check_image
from latch import EXPECTED, GROUP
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


def read(pc):
    return struct.unpack_from(">I", KERNEL, pc-0x690)[0]


class LatchTests(unittest.TestCase):
    def test_pointer_echo_and_promotion(self):
        self.assertEqual(GROUP, (2100, 2101, [10] + [16]*6))
        steps, rows = decode("next_latch", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 106))
        busy, full = 0x40000000, 0xC0000001
        for cid in range(2101, 2107):
            words = [r[5] for r in rows if r[1] == cid]
            self.assertEqual(words[:8], [busy, 0, 0, busy, 4, full, full, 0])
            self.assertEqual(words[8:14], [busy if cid < 2105 else 0, int(cid < 2105), 4, 0, 0, 0])
            second = 0x2A0800 if cid & 1 else 0x2A1000
            self.assertEqual(words[14], second)
            self.assertEqual(words[15], second ^ 0x1800 if cid >= 2103 else 0)

    def test_intervention_branches_and_delay_slots(self):
        def target(pc):
            return pc + 4 + (read(pc) & 65535) * 4

        self.assertEqual(target(0xA04), 0xB28)
        self.assertEqual(read(0xB2C), 0x341900FE)
        self.assertEqual(target(0xA0C), 0xA20)
        self.assertEqual(read(0xA10), 0x2F0E0004)
        self.assertEqual(target(0xA14), 0xA20)
        self.assertEqual(read(0xA18), 0xAD060000)
        self.assertEqual(read(0xA1C), 0xAD000004)
        self.assertEqual(read(0xA20), 0x8D0B000C)

    def test_count_deadline_and_poll_limit(self):
        count = ((read(0xADC) & 65535) << 16) | (read(0xAE0) & 65535)
        self.assertEqual(count, 1024 * 1520 * 46_875_000 // 48_681_812)
        self.assertEqual((read(0xAE4) & 65535) << 16, 524288)
        self.assertEqual(read(0xB0C), 0x341900FF)

    def test_reject_wrong_result_even_if_guest_agrees(self):
        for index in range(106):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_latch", 42, fixture(index))

    def test_reject_bad_symbols_and_every_changed_word(self):
        symbols = "80000690 <probe_latch>:\n80000b4c <probe_latch_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("b4c", "b50")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
