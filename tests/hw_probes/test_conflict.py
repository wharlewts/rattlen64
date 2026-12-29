"""Reject broken command encodings, status gates and simultaneous outcomes."""
from itertools import product
import unittest

import check_conflict
import conflict
from run import decode
from test_ip2_predictions import fixture


class ConflictTests(unittest.TestCase):
    def test_all_words(self):
        symbols = "80000690 <probe_conflict>:\n80001828 <probe_conflict_end>:\n"
        image = bytearray(0x1290) + check_conflict.KERNEL
        self.assertEqual(check_conflict.check_image(symbols, image), 0x80000690)
        for bad in ("", symbols * 2, symbols.replace("0690", "06a0")):
            with self.assertRaises(ValueError):
                check_conflict.check_image(bad, image)
        for offset in range(0x1290, len(image), 4):
            image[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                check_conflict.check_image(symbols, image)
            image[offset] ^= 1

    def test_all_records(self):
        _, rows = decode("next_conflict", 42, fixture(conflict))
        self.assertEqual([r[5] for r in rows], list(conflict.EXPECTED.values()))
        for seq in range(len(rows)):
            with self.subTest(seq=seq), self.assertRaises(ValueError):
                decode("next_conflict", 42, fixture(conflict, seq))

    def test_full_matrix(self):
        trials = set(conflict.TRIALS.values())
        self.assertEqual(len(trials), 116)
        for initial, mi, sp in product(range(4), repeat=3):
            self.assertIn((initial, mi, sp, False, 0), trials)
            if mi and sp:
                self.assertIn((initial, mi, sp, True, 0), trials)
        for initial, status in product(range(4), (2, 3, 0x402, 0x403)):
            self.assertIn((initial, 3, 3, False, status), trials)
        self.assertTrue(all(not (s & 1) or (s & 2) for _, _, _, _, s in trials))

    def test_discriminators(self):
        # Pending SP, mask initially clear. Sending both MI bits isolates
        # set from clear, with the source unchanged.
        self.assertEqual(conflict.prediction((1901, 12)), 0x00C1C140)
        self.assertEqual(conflict.prediction((1901, 12), "clear", "clear"), 0x00404040)
        # Pending, enabled SP. Sending both SP bits isolates keep from clear.
        self.assertEqual(conflict.prediction((1903, 3)), 0x00C1C1C1)
        self.assertEqual(conflict.prediction((1903, 3), "clear", "clear"), 0x000101C1)
        self.assertEqual(conflict.prediction((1911, 3)), 0x07C1C1C1)
        result = conflict.score(conflict.EXPECTED)
        self.assertEqual(result["errors_by_mask_source"]["clear_clear"], 54)
        self.assertEqual(result["errors_by_mask_source"]["keep_keep"], 22)
        self.assertEqual(result["controls"], 52)
        for mi, sp in product(("clear", "set", "keep"), repeat=2):
            words = {k: conflict.prediction(k, mi, sp) for k in conflict.TRIALS}
            words[1912, 0] = conflict.MAGIC
            result = conflict.score(words)
            self.assertEqual(result["context_errors"] + result["late_drift"] + result["control_errors"], 0)
            self.assertEqual([k for k, v in result["errors_by_mask_source"].items() if v == 0],
                             [f"{mi}_{sp}"])

    def test_invalid_and_drifting(self):
        words = conflict.EXPECTED.copy()
        words[1900, 0] ^= 1 << 15
        words[1908, 0] ^= 1 << 24
        result = conflict.score(words)
        self.assertEqual([result[k] for k in ("context_errors", "late_drift", "control_errors")], [1, 1, 1])
        words[1912, 0] ^= 1
        with self.assertRaises(ValueError):
            conflict.score(words)
        del words[1900, 0]
        with self.assertRaises(ValueError):
            conflict.score(words)
