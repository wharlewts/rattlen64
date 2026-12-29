"""Negative controls for SI readback hypotheses and DMA exclusion."""
from collections import Counter
import struct
import unittest

from check_sibits import BASE, KERNEL, check_image
from physical import build_pair
from run import decode
from sibits import ARES_MISTER, EXPECTED, GROUP, MUPEN, STATUS, address_table, diagnose, predicted
from test_run import session


def stream(words, discovery):
    def replace(rows):
        rows[:] = [[seq, *k, 0, 0, 0, words[k], w, 42] if discovery else
                   [seq, *k, 0, words[k], words[k], 0, 0, 42]
                   for seq, (k, w) in enumerate(EXPECTED.items(), 1)]
    return session(replace)


class SIReadbackTests(unittest.TestCase):
    def test_predictions(self):
        self.assertEqual(GROUP, (1950, 1951, [5, 22, 22, 22, 22, 22, 4]))
        self.assertEqual(len(EXPECTED), 119)
        addresses = (0x00275480, 0x00675487, 0x00675488, 0x0027548f, 0x00275487)
        for cid, start in enumerate(addresses, 1951):
            step = -1 if start & 7 else 1
            for n in range(8):
                addr = start + n * step
                for i in (2 + 2*n, 3 + 2*n):
                    self.assertEqual(EXPECTED[cid, i], addr & 0xfffffc)
                    self.assertEqual(MUPEN[cid, i], addr)
                    self.assertEqual(ARES_MISTER[cid, i], addr & 0xfffff8)
            for control in (0, 1, 18, 19):
                self.assertEqual(EXPECTED[cid, control], 0x0027a9c0)
        for words, a, b in ((MUPEN, 0, 70), (ARES_MISTER, 70, 0), (address_table(3), 60, 40)):
            result = diagnose(words)
            self.assertTrue(all(result[k] for k in ("aligned", "repeat", "reverse", "controls")))
            self.assertEqual((result["mupen_differences"], result["ares_mister_differences"]), (a, b))

    def test_drift_and_status(self):
        for key, field in (((1951, 2), "aligned"), ((1952, 5), "repeat"),
                           ((1955, 16), "reverse"), ((1956, 1), "controls"),
                           ((1954, 21), "controls"), ((1952, 20), "controls")):
            self.assertFalse(diagnose({**MUPEN, key: MUPEN[key] ^ 8})[field])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            diagnose({(1950, 0): 0xdeadbeef})
        for fixture in (None, "pak", "sticky", "both"):
            words = {k: predicted(*k, w, fixture) for k, w in EXPECTED.items()}
            changed = {k for k in EXPECTED if EXPECTED[k] != words[k]}
            self.assertEqual(changed, STATUS if fixture in ("sticky", "both") else set())
            self.assertTrue(diagnose(words)["controls"])
            self.assertEqual(decode("next_sibits", 42, stream(words, True),
                                    discovery=True, fixture=fixture)[0], 100)
        with self.assertRaisesRegex(ValueError, "controller state"):
            build_pair("next_sibits", None, None, None)

    def test_corrupt_outputs(self):
        self.assertEqual(decode("next_sibits", 42, stream(EXPECTED, False))[0], 100)
        for key in EXPECTED:
            words = {**EXPECTED, key: EXPECTED[key] ^ 1}
            for discovery in (False, True):
                with self.subTest(key=key, discovery=discovery), self.assertRaises(ValueError):
                    decode("next_sibits", 42, stream(words, discovery), discovery=discovery)

    def test_no_dma_and_pinned_words(self):
        # SW with a1 as its base can only program DRAM_ADDR or acknowledge SI.
        stores = Counter(w & 0xffff for (w,) in struct.iter_unpack(">I", KERNEL)
                         if w >> 26 == 43 and (w >> 21) & 31 == 5)
        self.assertEqual(stores, {0: 51, 24: 2})
        self.assertEqual(len(KERNEL), 722 * 4)
        labels = "80000690 <probe_sibits>:\n800011d8 <probe_sibits_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(labels, rom), BASE)
        for pos in range(0x1290, len(rom), 4):
            rom[pos+3] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check_image(labels, rom)
            rom[pos+3] ^= 1
        for bad in (labels * 2, labels.replace("11d8", "11d4"), labels.replace("0690", "0694")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
