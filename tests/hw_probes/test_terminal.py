"""Offline negative controls for the guarded DP terminal window."""
import struct
import unittest

from check_terminal import BASE, KERNEL, SETUP, TRIAL, check_image
from terminal import CASES, COMPLETE, LENGTHS, EXPECTED, GROUP, SET, START, diagnose
from run import decode
from test_run import session


def stream(words, discovery=False):
    def replace(rows):
        rows[:] = [[seq, *k, 0, 0, 0, words[k], w, 42] if discovery else
                   [seq, *k, 0, words[k], words[k], 0, 0, 42]
                   for seq, (k, w) in enumerate(EXPECTED.items(), 1)]
    return session(replace)


class TerminalTests(unittest.TestCase):
    def test_prediction_and_mutations(self):
        self.assertEqual(GROUP, (2620, 2621, [1, 31, 31, 31, 31]))
        self.assertEqual(len(EXPECTED), 125)
        for discovery in (False, True):
            self.assertEqual(decode("next_terminal", 42, stream(EXPECTED, discovery),
                                    discovery=discovery)[0], 100)
            for key in EXPECTED:
                words = EXPECTED.copy()
                words[key] ^= 1
                with self.subTest(key=key, discovery=discovery), self.assertRaises(ValueError):
                    decode("next_terminal", 42, stream(words, discovery), discovery=discovery)

    @staticmethod
    def measurements(delay=1):
        words = EXPECTED.copy()
        for cid in CASES:
            end = START + 8*LENGTHS[cid]
            first = 2 if cid < 2623 else 3
            words[cid, 1] = 0x120
            for i, off in enumerate((2, 5, 8, 11, 13, 15, 17, 19)):
                status = 4 if cid in SET and i < 7 else 0
                if i < first + delay and i < 7:
                    status |= 0x40
                current = START + 8*(10, 30, 70)[i] if i < first else end
                irq = 32 if i >= first + delay else 0
                if i < 3:
                    words[cid, off] = status
                    words[cid, off+2] = irq
                else:
                    words[cid, off] = status << 8 | irq
                words[cid, off+1] = current
        return words

    def test_preregistered_windows(self):
        self.assertEqual(EXPECTED[2620, 0], COMPLETE)
        self.assertEqual([EXPECTED[cid, 2] for cid in CASES], [0, 4, 4, 0])
        self.assertEqual([EXPECTED[cid, 3] for cid in CASES], [0x2e0230]*2 + [0x2e0270]*2)
        report = diagnose(EXPECTED)
        self.assertTrue(report["recovered"])
        self.assertFalse(report["bracketed"])
        self.assertIsNone(report["short"]["delayed"])
        for delay in (0, 1):
            report = diagnose(self.measurements(delay))
            self.assertTrue(report["bracketed"])
            for pair in ("short", "reserved"):
                result = report[pair]
                self.assertTrue(result["predicted_crossing"] and result["same_windows"])
                self.assertEqual(result["delayed"], bool(delay))
                self.assertEqual(result["coincident"], not delay)
            self.assertEqual(report["windows"][2621]["first_end"], "after1024")
            self.assertEqual(report["windows"][2624]["first_end"], "after1280")

    def test_separate_disagreement_from_missing_irq(self):
        words = self.measurements()
        words[2623, 11] |= 32
        report = diagnose(words)
        self.assertTrue(report["short"]["delayed"])
        self.assertFalse(report["reserved"]["delayed"] or report["reserved"]["same_windows"])
        self.assertFalse(report["reserved"]["coincident"])
        words[2623, 10] = 32
        self.assertEqual(diagnose(words)["windows"][2623]["irq_with_short_current"], ["after1024"])
        report = diagnose(self.measurements(10))
        self.assertTrue(report["recovered"])
        self.assertIsNone(report["reserved"]["delayed"])
        self.assertIsNone(report["short"]["coincident"])
        self.assertIsNone(report["windows"][2622]["first_irq"])
        words = self.measurements()
        words[2624, 9] = START + 8*78
        self.assertFalse(diagnose(words)["reserved"]["predicted_crossing"])

    def test_fail_closed(self):
        words = self.measurements()
        for cid in CASES:
            for i in (0, *range(19, 31)):
                result = diagnose({**words, (cid, i): words[cid, i] ^ 1})
                self.assertFalse(result["recovered"] or result["bracketed"])
            for i, wrong in ((1, 0), (2, 4 if cid in SET else 0), (3, START+1),
                             (6, START-8), (9, START+8), (12, 0x2e0280), (13, 1),
                             (17, 0 if cid in SET else 1024), (7, 32)):
                with self.subTest(cid=cid, index=i):
                    self.assertFalse(diagnose({**words, (cid, i): wrong})["bracketed"])
        for stage in range(1, 15):
            report = diagnose({**words, (2620, 0): stage})
            self.assertEqual(report["stage"], stage)
            self.assertFalse(report["recovered"] or report["bracketed"])
        for bad in ({}, {**words, (2620, 0): True}, {**words, (2623, 2): 2**32}):
            with self.assertRaises(ValueError):
                diagnose(bad)

    def test_pin_entire_kernel(self):
        self.assertEqual(BASE + 4 * len(SETUP), TRIAL)
        self.assertEqual(len(KERNEL), 335 * 4)
        lines = ["80000690 <probe_terminal>:"]
        for i, word in enumerate(struct.unpack(">335I", KERNEL)):
            if BASE + i*4 == TRIAL:
                lines.append("80000718 <terminal_trial>:")
            lines.append(f"{BASE + i*4:08x}:\t{word:08x}")
        lines.append("80000bcc <probe_terminal_end>:")
        dis = "\n".join(lines)
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(dis, rom), BASE)
        for pos in range(0x1290, len(rom), 4):
            rom[pos + 3] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check_image(dis, rom)
            rom[pos + 3] ^= 1
        for bad in (dis + "\n" + dis, dis.replace("718 <", "71c <"), dis.replace("bcc <", "bc8 <"),
                    dis.replace("340e0040", "340e0041"), dis.replace("80000824:", "80000828:")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
