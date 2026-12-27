"""Small synthetic ledger checks for the controls in report.py."""

import unittest
from copy import deepcopy

from report import GAINS, TIMING, compare, timing


class TestReviewReports(unittest.TestCase):
    def test_changes(self):
        old = {k: {"status": "FAIL", "fb_crc32": "a"} for k in GAINS}
        new = {
            k: {"status": "PASS", "detail": "PASS=8/8 FAIL=0", "fb_crc32": "b"}
            for k in GAINS
        }
        extra = {"other": {"status": "PASS", "detail": "unchanged"}}
        self.assertEqual(compare(old, new, extra, new | extra, False)["pass"], 6)
        self.assertEqual(compare(new, new, extra, new | extra, True)["gains"], [])
        with self.assertRaises(ValueError):
            compare(old, new, extra, new | extra, True)
        with self.assertRaises(ValueError):
            compare(old, new, extra, new, False)
        self.assertIsNone(compare(new, new, extra, None, True)["pass"])
        with self.assertRaises(ValueError):
            compare(old, new, extra, None, False)
        mutated = deepcopy(new | extra)
        mutated["other"]["detail"] = "still pass, different result"
        with self.assertRaises(ValueError):
            compare(old, new, extra, mutated, False)

    def test_row_arithmetic(self):
        before = {
            name: {
                "timing_counts": [
                    {"op": i, "actual": 10, "target": 9, "delta": 1} for i in range(n)
                ]
            }
            for name, n in TIMING.items()
        }
        after = deepcopy(before)
        name = next(iter(TIMING))
        row = after[name]["timing_counts"][0]
        row["actual"] += 1
        with self.assertRaises(ValueError):
            timing(before, after)
        row["delta"] += 1
        self.assertEqual(timing(before, after)[name]["worse"], 1)
        row["target"] -= 1
        row["delta"] += 1
        with self.assertRaises(ValueError):
            timing(before, after)
