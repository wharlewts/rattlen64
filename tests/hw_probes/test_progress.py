"""Offline negative controls for the guarded DP progress window."""
import struct
import unittest

from check_progress import BASE, KERNEL, SETUP, TRIAL, check_image
from progress import CASES, COMPLETE, END, EXPECTED, GROUP, SET, START, diagnose
from run import decode
from test_run import session


def stream(words, discovery=False):
    def replace(rows):
        rows[:] = [[seq, *k, 0, 0, 0, words[k], w, 42] if discovery else
                   [seq, *k, 0, words[k], words[k], 0, 0, 42]
                   for seq, (k, w) in enumerate(EXPECTED.items(), 1)]
    return session(replace)


class ProgressTests(unittest.TestCase):
    def test_prediction_and_mutations(self):
        self.assertEqual(GROUP, (2560, 2561, [1, 30, 30, 30, 30]))
        self.assertEqual(len(EXPECTED), 121)
        for discovery in (False, True):
            self.assertEqual(decode("next_progress", 42, stream(EXPECTED, discovery),
                                    discovery=discovery)[0], 100)
            for key in EXPECTED:
                words = EXPECTED.copy()
                words[key] ^= 1
                with self.subTest(key=key, discovery=discovery), self.assertRaises(ValueError):
                    decode("next_progress", 42, stream(words, discovery), discovery=discovery)

    @staticmethod
    def plateau():
        words = EXPECTED.copy()
        for cid in CASES:
            words[cid, 1] = 0x100
            for index, offset in ((2, 64), (5, 128), (8, 960), (11, 16384)):
                if cid in SET:
                    offset = min(offset, 128)
                if offset < END - START:
                    words[cid, index] = 0x40 | (4 if cid in SET else 0)
                    words[cid, index+1] = START + offset
                    words[cid, index+2] = 0
        return words

    def test_classify_independent_signatures(self):
        self.assertEqual(EXPECTED[2560, 0], COMPLETE)
        self.assertEqual([EXPECTED[cid, 2] for cid in CASES], [0, 4, 4, 0])
        report = diagnose(EXPECTED)
        self.assertTrue(report["recovered"] and report["controls"])
        self.assertFalse(report["bracketed"] or report["asynchronous_controls"])
        self.assertFalse(report["set_only_plateau"])
        words = self.plateau()
        report = diagnose(words)
        self.assertTrue(report["bracketed"] and report["asynchronous_controls"])
        self.assertTrue(report["set_only_plateau"])
        for cid in SET:
            for i in (8, 11):
                words[cid, i] = 4
                words[cid, i+1] = END
                words[cid, i+2] = 0
        report = diagnose(words)
        self.assertTrue(report["bracketed"])
        self.assertFalse(report["set_only_plateau"])
        self.assertEqual(report["windows"][2562]["end_without_irq"], ("after1024", "held"))

    def test_fail_closed(self):
        words = self.plateau()
        for cid in CASES:
            for i in (0, 17, 18, *range(20, 30)):
                result = diagnose({**words, (cid, i): words[cid, i] ^ 1})
                self.assertFalse(result["recovered"] or result["bracketed"] or result["set_only_plateau"])
            for i, wrong in ((1, 0), (2, 4 if cid in SET else 0), (3, START+1),
                             (6, START-8), (9, START+8), (12, END+8), (13, 1), (14, 4),
                             (11, 0 if cid in SET else 4), (7, 32)):
                with self.subTest(cid=cid, index=i):
                    self.assertFalse(diagnose({**words, (cid, i): wrong})["set_only_plateau"])
        for stage in range(1, 14):
            report = diagnose({**words, (2560, 0): stage})
            self.assertEqual(report["stage"], stage)
            self.assertFalse(report["recovered"] or report["bracketed"] or report["set_only_plateau"])
        for bad in ({}, {**words, (2560, 0): True}, {**words, (2563, 2): 2**32}):
            with self.assertRaises(ValueError):
                diagnose(bad)

    def test_pin_entire_kernel(self):
        self.assertEqual(BASE + 4 * len(SETUP), TRIAL)
        self.assertEqual(len(KERNEL), 285 * 4)
        lines = ["80000690 <probe_progress>:"]
        for i, word in enumerate(struct.unpack(">285I", KERNEL)):
            if BASE + i*4 == TRIAL:
                lines.append("8000076c <progress_trial>:")
            lines.append(f"{BASE + i*4:08x}:\t{word:08x}")
        lines.append("80000b04 <probe_progress_end>:")
        dis = "\n".join(lines)
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(dis, rom), BASE)
        for pos in range(0x1290, len(rom), 4):
            rom[pos + 3] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check_image(dis, rom)
            rom[pos + 3] ^= 1
        for bad in (dis + "\n" + dis, dis.replace("76c <", "770 <"), dis.replace("b04 <", "b00 <"),
                    dis.replace("340e0040", "340e0041"), dis.replace("80000824:", "80000828:")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
