"""Offline regression checks on reduced results and synthetic sessions."""
import copy
import json
import unittest

import log_review as review


class LogReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs = review.ledger()
        cls.data = json.loads(review.REVIEW.read_bytes())
        cls.totals = review.summary(cls.data, cls.jobs)

    def test_inventory(self):
        self.assertEqual(review.encoded(self.data), review.REVIEW.read_text())
        self.assertEqual(self.data["observer_drift"], {
            "framed": {"obs-repeat-next_repeat-pipeline": ["2500.0"],
                       "obs-terminal-next_terminal-pipeline": ["2621.3"]}, "drain": {}})
        for mode, expected in [("cold", (98, 40, 8864, 5000, 4992, 18, 4, 4, 0, 22)),
                               ("warm", (70, 40, 6840, 6840, 6840, 14, 23, 198, 37, 36))]:
            fields = ("jobs", "failed", "planned", "overlap_rows", "wait_rows", "step_only",
                      "word_jobs", "changed_words", "primer_changed", "steps_changed")
            self.assertEqual(tuple(self.totals[mode][key] for key in fields), expected)
        for row in self.jobs.values():
            if row["job"].endswith("-default"):
                self.assertEqual(row["framed_result"], "pass")
                self.assertEqual(row["framed_sha256"], row["drain_sha256"])

    def test_errors(self):
        for mode, expected in {"cold_IP2": (28, 28, 0, 4, 0), "cold_DP": (8, 8, 0, 0, 0),
                               "cold_AI": (4, 4, 0, 0, 0), "warm_AI": (44, 44, 0, 0, 0),
                               "warm_DP": (168, 168, 0, 0, 5), "warm_IP2": (949, 1012, 65, 128, 0),
                               "warm": (1161, 1224, 65, 128, 5)}.items():
            fields = ("overlap_errors", "wait_errors", "fixed", "introduced", "different_wrong")
            self.assertEqual(tuple(self.totals[mode][k] for k in fields), expected)
        moved = {k for k, row in self.data["pipeline"].items() if row[2] != row[3]}
        self.assertEqual(moved, {f"build-next_{group}{suffix}-pipeline" for group in ("repeat", "swap")
                                for suffix in ("", "-silent")})

    def test_reject_changed_records(self):
        for key, index, value in [("build-next_repeat-pipeline", 10, "2500.2"),
                                  ("obs-phase-next_phase-pipeline", 6, 8),
                                  ("build-next_ai-pipeline", 0, 1),
                                  ("obs-edges-next_edges-pipeline", 1, 8)]:
            data = copy.deepcopy(self.data)
            data["pipeline"][key][index] = value
            with self.assertRaises(ValueError):
                review.summary(data, self.jobs)
        data = copy.deepcopy(self.data)
        data["pipeline"].popitem()
        with self.assertRaises(ValueError):
            review.summary(data, self.jobs)

    def test_step_only_and_unknown_difference(self):
        words = [((2500, 0), 0, 0)]
        a = (10, 20, words, b"same")
        self.assertEqual(review.compare("next_repeat", a, (15, 16, words, b"same")),
                         [5, -4, 1, 1, 0, 0, 0, 0, 0, None, None])
        with self.assertRaises(ValueError):
            review.compare("next_repeat", a, (10, 20, words, b"other"))

    def test_common_prefix_and_value_changes(self):
        a = (0, 30, [((2500, 0), 0, 0), ((2500, 1), 0, 1024)], b"a")
        b = (0, 20, [((2500, 0), 0, 1024)], b"b")
        self.assertEqual(review.compare("next_repeat", a, b),
                         [0, -10, 2, 1, 1, 1, 0, 1, 0, "2500.1", "2500.0"])
        dp = (0, 1, [((2561, 3), 64, 16)], b"a")
        self.assertEqual(review.compare("next_progress", dp, (0, 2, [((2561, 3), 64, 24)], b"b"))[8], 1)
        for key, expected, value in [((2500, 0), 0, 1), ((2500, 1), 0, 0), ((2500, 0), 1024, 1024)]:
            with self.assertRaises(ValueError):
                review.compare("next_repeat", b, (0, 30, [(key, expected, value)], b"c"))


if __name__ == "__main__":
    unittest.main()
