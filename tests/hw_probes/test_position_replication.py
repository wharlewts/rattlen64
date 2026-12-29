"""Boundary tests and replay for the second position experiment."""
from copy import deepcopy
import unittest

import position_replication as p


class Replication(unittest.TestCase):
    def test_thresholds(self):
        for t in "FLM":
            self.assertFalse(p.classify(t, "160", 640, 640))
            self.assertFalse(p.classify(t, "160", 631, 649))
            self.assertEqual(p.classify(t, "160", 641, 642), t == "L")
            self.assertEqual(p.classify(t, "160", -1, 639), t != "L")
        for t in "LM":
            self.assertFalse(p.classify(t, "240", -256, -256))
            self.assertEqual(p.classify(t, "240", -258, -257), t == "M")
            self.assertEqual(p.classify(t, "240", -255, 0), t == "L")
        self.assertIsNone(p.classify("F", "240", 0, 0))

    def test_replay(self):
        report = p.score(p.read(p.REPEAT))
        self.assertEqual(report["misses"], [])
        self.assertEqual(report["unresolved_hardware"], 144)
        self.assertEqual(sum(v["bounds_changed"] for v in report["outcomes"].values()), 20)
        self.assertEqual(sum(v["matched"] for v in report["outcomes"].values()), 120)
        self.assertEqual(report["outcomes"]["F240"]["unscored"], 24)

    def test_reject_changed_inputs(self):
        doc = p.read(p.REPEAT)
        for fault in ("ref", "vector", "length"):
            copy = deepcopy(doc)
            data = copy["positions"]
            if fault == "ref":
                copy["frozen"] = "f"*64
            elif fault == "vector":
                next(iter(data["vectors"].values()))[1] ^= 1
            else:
                data["series"]["FB110"]["160"]["pipeline"]["silent"].pop()
            with self.assertRaises(ValueError):
                p.score(copy)
