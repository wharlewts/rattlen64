"""Offline negative controls for the guarded DP flush window."""
import unittest

from check_flush import BASE, KERNEL, SETUP, TRIAL, check_image
from flush import COMPLETE, END, EXPECTED, GROUP, diagnose
from run import decode
from test_run import session


def stream(words, discovery=False):
    def replace(rows):
        rows[:] = [[seq, *k, 0, 0, 0, words[k], w, 42] if discovery else
                   [seq, *k, 0, words[k], words[k], 0, 0, 42]
                   for seq, (k, w) in enumerate(EXPECTED.items(), 1)]
    return session(replace)


class FlushTests(unittest.TestCase):
    def test_prediction_and_mutations(self):
        self.assertEqual(GROUP, (1750, 1751, [1, 24, 24, 24]))
        self.assertEqual(len(EXPECTED), 73)
        for discovery in (False, True):
            self.assertEqual(decode("next_flush", 42, stream(EXPECTED, discovery),
                                    discovery=discovery)[0], 100)
            for key in EXPECTED:
                words = EXPECTED.copy()
                words[key] ^= 1
                with self.subTest(key=key, discovery=discovery), self.assertRaises(ValueError):
                    decode("next_flush", 42, stream(words, discovery), discovery=discovery)

    def test_bracket_and_recovery(self):
        self.assertEqual(EXPECTED[1750, 0], COMPLETE)
        self.assertEqual([EXPECTED[cid, 2] for cid in (1751, 1752, 1753)], [0, 4, 0])
        self.assertTrue(diagnose(EXPECTED)["recovered"])
        self.assertTrue(diagnose(EXPECTED)["controls"])
        self.assertFalse(diagnose(EXPECTED)["bracketed"])
        words = EXPECTED.copy()
        words[1752, 1] = 0x100
        words[1752, 2] = 0x44
        words[1752, 3] = 0
        words[1752, 4] = 0
        words[1752, 7] = 0
        self.assertTrue(diagnose(words)["bracketed"])
        self.assertEqual(diagnose(words)["held"], (4, END, 0))
        for cid, i, wrong in ((1752, 1, 0), (1752, 2, 4), (1752, 1, 16),
                              (1752, 2, 0x40), (1752, 5, 0), (1752, 8, 4),
                              (1751, 13, 0), (1753, 7, 0)):
            self.assertFalse(diagnose({**words, (cid, i): wrong})["bracketed"])
        for cid in (1751, 1752, 1753):
            for i in (0, 11, 12, *range(14, 24)):
                result = diagnose({**words, (cid, i): words[cid, i] ^ 1})
                self.assertFalse(result["recovered"] or result["bracketed"])
        for stage in range(1, 14):
            report = diagnose({(1750, 0): stage})
            self.assertEqual(report["stage"], stage)
            self.assertFalse(report["recovered"] or report["bracketed"])

    def test_pin_entire_kernel(self):
        self.assertEqual(BASE + 4 * len(SETUP), TRIAL)
        labels = "80000690 <probe_flush>:\n8000076c <trial>:\n80000aa4 <probe_flush_end>:\n"
        self.assertEqual(len(KERNEL), 261 * 4)
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(labels, rom), BASE)
        for pos in range(0x1290, len(rom), 4):
            rom[pos + 3] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check_image(labels, rom)
            rom[pos + 3] ^= 1
        for bad in (labels + labels, labels.replace("76c", "770"), labels.replace("aa4", "aa0")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
