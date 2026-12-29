"""Cross-check the entire IP2 instruction and result matrix."""
import struct
import unittest

from check_fine import BASE, KERNEL, check_image
from check_gap import KERNEL as ORIGINAL
from gap import pcs as original_pcs
from fine import GAPS, EXPECTED, pcs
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


class FineTests(unittest.TestCase):
    def test_telemetry(self):
        steps, rows = decode("next_fine", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 79))
        self.assertEqual([row[5] for row in rows], [0x46494E31] + [0x201]*78)
        for i in range(79):
            with self.subTest(row=i), self.assertRaises(ValueError):
                decode("next_fine", 42, fixture(i))

    def test_matrix(self):
        self.assertEqual(sorted(GAPS), list(range(4, 17)))
        stores = set()
        for cid, gap in enumerate(GAPS, 1300):
            for index in (0, 3):
                store, early = pcs(cid, index)
                for repeat in (1, 2):
                    self.assertEqual(pcs(cid, index + repeat), (store, early))
                self.assertEqual(store % 32, 28 if index else 8)
                self.assertEqual(early, store + (gap+1)*4)
                words = struct.unpack_from(f">{gap+2}I", KERNEL, store-BASE)
                self.assertEqual(words, (0xAD8F000C, *(0,)*gap, 0x40186800))
                stores.add(store)
        self.assertEqual(len(stores), 26)

    def test_same_address_controls(self):
        for cid, prior in ((1308, 1184), (1310, 1185), (1312, 1186)):
            for index, previous in ((0, 0), (3, 2)):
                store, sample = pcs(cid, index)
                self.assertEqual((store, sample), original_pcs(prior, previous))
                start = store - BASE - (92 if index else 72)
                end = sample - BASE + 23*4
                self.assertEqual(KERNEL[start:end], ORIGINAL[start:end])

    def test_all_words(self):
        symbols = "80000690 <probe_fine>:\n8000313c <probe_fine_end>:\n"
        image = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, image), BASE)
        for i in range(0x1290, len(image), 4):
            image[i+3] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i+3] ^= 1
        for bad in ("", symbols * 2, symbols.replace("313c", "3900")):
            with self.assertRaises(ValueError):
                check_image(bad, image)
