"""Offline negative controls for the guarded DP earlyack window."""
import struct
import unittest

from check_earlyack import BASE, KERNEL, SETUP, TRIAL, check_image
from earlyack import CASES, COMPLETE, LENGTHS, EXPECTED, GROUP, ACK, START, diagnose
from check_terminal import KERNEL as REFERENCE
from run import decode
from test_run import session


def stream(words, discovery=False):
    def replace(rows):
        rows[:] = [[seq, *k, 0, 0, 0, words[k], w, 42] if discovery else
                   [seq, *k, 0, words[k], words[k], 0, 0, 42]
                   for seq, (k, w) in enumerate(EXPECTED.items(), 1)]
    return session(replace)


class EarlyAckTests(unittest.TestCase):
    def test_prediction_and_mutations(self):
        self.assertEqual(GROUP, (2760, 2761, [1, 31, 31, 31, 31]))
        self.assertEqual(len(EXPECTED), 125)
        for discovery in (False, True):
            self.assertEqual(decode("next_earlyack", 42, stream(EXPECTED, discovery),
                                    discovery=discovery)[0], 100)
            for key in EXPECTED:
                words = EXPECTED.copy()
                words[key] ^= 1
                with self.subTest(key=key, discovery=discovery), self.assertRaises(ValueError):
                    decode("next_earlyack", 42, stream(words, discovery), discovery=discovery)

    @staticmethod
    def measurements():
        words = EXPECTED.copy()
        for cid in CASES:
            end = START + LENGTHS[cid]*8
            words[cid, 1] = 0x120
            for i, n in ((2, 10), (5, 30), (8, 70)):
                words[cid, i] = 0x60 if n == LENGTHS[cid] else 0x160
                words[cid, i+1] = START + n*8
                words[cid, i+2] = 0
            words[cid, 11] = (0x60 << 8) | (0x60 << 19)
            words[cid, 12] = end
            for i in (13, 15, 17, 19):
                words[cid, i] = 32
        return words

    def test_equal_prefix_and_matched_write(self):
        first, store = 0x80000824 - BASE, 0x800008d8 - BASE
        self.assertEqual(store - first, 45*4)
        self.assertEqual(KERNEL[first:store], REFERENCE[first:store])
        self.assertEqual(struct.unpack_from(">4I", KERNEL, store-4),
                         (0x8d380008, 0xad230000, 0x8d19000c, 0x8d220008))
        self.assertEqual([cid for cid, n in zip(CASES, (4, 3, 2, 1))
                          if ((n - 2) & 0xffffffff) < 2], list(ACK))

    def test_model_has_already_raised(self):
        self.assertEqual(EXPECTED[2760, 0], COMPLETE)
        model = diagnose(EXPECTED)
        self.assertTrue(model["recovered"])
        self.assertFalse(model["bracketed"])
        self.assertIsNone(model["short"]["later_irq"])
        for cid, window in model["windows"].items():
            self.assertEqual(window["samples"]["before_write"][2], 32)
            self.assertEqual(window["post_irq"], 0 if cid in ACK else 32)

    def test_later_irq_suppression_and_shift(self):
        for pair, cid in (("short", 2762), ("reserved", 2763)):
            words = self.measurements()
            report = diagnose(words)
            self.assertTrue(report["bracketed"])
            self.assertTrue(report[pair]["later_irq"] and report[pair]["same_window"])
            self.assertEqual(report["windows"][cid]["first_later"], "after2048")
            words[cid, 13] = 0
            shifted = diagnose(words)[pair]
            self.assertTrue(shifted["later_irq"])
            self.assertFalse(shifted["same_window"])
            for i in (15, 17, 19):
                words[cid, i] = 0
            self.assertTrue(diagnose(words)[pair]["suppressed_through_idle"])
            control = 2761 if pair == "short" else 2764
            for i in (13, 15, 17, 19):
                words[control, i] = 0
            self.assertIsNone(diagnose(words)[pair]["suppressed_through_idle"])

    def test_reject_ambiguous_windows_and_unsafe_recovery(self):
        words = self.measurements()
        for cid in CASES:
            pair = "short" if cid < 2763 else "reserved"
            for i, toggle in ((11, 32), (11, 1 << 30), (11, 1 << 31), (11, 1 << 24),
                              (11, 1 << 13), (12, 8), (15, 32), (17, 0x6000)):
                with self.subTest(cid=cid, i=i, toggle=toggle):
                    changed = {**words, (cid, i): words[cid, i] ^ toggle}
                    self.assertFalse(diagnose(changed)[pair]["eligible"])
                    self.assertIsNone(diagnose(changed)[pair]["later_irq"])
            for i in (0, *range(19, 31)):
                result = diagnose({**words, (cid, i): words[cid, i] ^ 1})
                self.assertFalse(result["recovered"] or result["bracketed"])
        for stage in range(1, 15):
            report = diagnose({**words, (2760, 0): stage})
            self.assertEqual(report["stage"], stage)
            self.assertFalse(report["recovered"] or report["bracketed"])
        for bad in ({}, {**words, (2760, 0): True}, {**words, (2763, 2): 2**32}):
            with self.assertRaises(ValueError):
                diagnose(bad)

    def test_pin_entire_kernel(self):
        self.assertEqual(BASE + 4 * len(SETUP), TRIAL)
        self.assertEqual(len(KERNEL), 345 * 4)
        lines = ["80000690 <probe_earlyack>:"]
        for i, word in enumerate(struct.unpack(">345I", KERNEL)):
            if BASE + i*4 == TRIAL:
                lines.append("80000718 <earlyack_trial>:")
            lines.append(f"{BASE + i*4:08x}:\t{word:08x}")
        lines.append("80000bf4 <probe_earlyack_end>:")
        dis = "\n".join(lines)
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(dis, rom), BASE)
        for pos in range(0x1290, len(rom), 4):
            rom[pos + 3] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check_image(dis, rom)
            rom[pos + 3] ^= 1
        for bad in (dis + "\n" + dis, dis.replace("718 <", "71c <"), dis.replace("bf4 <", "bf0 <"),
                    dis.replace("340e0040", "340e0041"), dis.replace("80000824:", "80000828:")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
