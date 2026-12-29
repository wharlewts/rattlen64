"""Cross-check the entire IP2 instruction and result matrix."""
import struct
import unittest

from check_gap import BASE, KERNEL, check_image
from gap import GAPS, EXPECTED, pcs
from run import decode
from test_run import session


def fixture(changed=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if changed is not None:
            rows[changed][4] ^= 0x400
            rows[changed][5] ^= 0x400
    return session(replace)


class GapTests(unittest.TestCase):
    def test_telemetry(self):
        steps, rows = decode("next_gap", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 65))
        self.assertEqual([row[5] for row in rows], [0x47415031] + [0x201]*64)
        for i in range(65):
            with self.subTest(row=i), self.assertRaises(ValueError):
                decode("next_gap", 42, fixture(i))

    def test_instruction_cross_product(self):
        self.assertEqual(GAPS, (0, 1, 2, 3, 4, 8, 16, 32))
        stores = set()
        for cid, gap in enumerate(GAPS, 1180):
            for index in (0, 2, 4, 6):
                store, early = pcs(cid, index)
                self.assertEqual(pcs(cid, index + 1), (store, early))
                self.assertEqual(store % 32, 28 if index & 2 else 8)
                self.assertEqual(early, store + (gap+1)*4)
                words = struct.unpack_from(f">{gap+2}I", KERNEL, store-BASE)
                slots = (0x340E0001, 0x34030002)*16 if index & 4 else (0,)*32
                self.assertEqual(words, (0xAD8F000C, *slots[:gap], 0x40186800))
                stores.add(store)
        self.assertEqual(len(stores), 32)

    def test_all_words(self):
        symbols = "80000690 <probe_gap>:\n800038fc <probe_gap_end>:\n"
        image = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, image), BASE)
        for i in range(0x1290, len(image), 4):
            image[i+3] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i+3] ^= 1
        for bad in ("", symbols * 2, symbols.replace("38fc", "3900")):
            with self.assertRaises(ValueError):
                check_image(bad, image)
