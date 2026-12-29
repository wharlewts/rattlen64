"""Exercise linked VI evidence and the frozen position predictions."""
from copy import deepcopy
import unittest

import slot_replay as study


class SlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study.read(study.TOOL/"slots.json")
        cls.scores, cls.positions = study.evaluate(cls.data)
        cls.totals = study.summarize(cls.scores, cls.positions)

    def test_equal_span(self):
        totals = self.totals["equal"]
        self.assertEqual(len(totals), 72)
        self.assertEqual(sum(d["disagreement"] for d in totals.values()), 898)
        self.assertEqual(sum(d["undecided"] for d in totals.values()), 20)
        self.assertEqual(sum(d["overlap"] for d in totals.values()), 21)
        self.assertEqual(min(totals, key=lambda k: totals[k]["distance"]), "LB113")
        self.assertEqual(totals["LB113"], dict(disagreement=8, undecided=0, distance=9502, overlap=0))
        self.assertEqual([n for n, d in totals.items() if d["disagreement"] == 0], ["LB013"])
        self.assertEqual(totals["LB013"]["overlap"], 0)

    def test_position_ranges(self):
        self.assertEqual(len(self.positions), 144)
        for (timing, span), expected in {
            ("F", "160"): (-481, 394), ("L", "160"): (884, 1510), ("M", "160"): (-421, 164),
            ("F", "240"): (-447, 649), ("L", "240"): (-3, 4721), ("M", "240"): (-1636, -436),
        }.items():
            pairs = [r["bounds"] for r in self.positions if r["span"] == span and r["name"][0] == timing]
            self.assertEqual(len(pairs), 24)
            self.assertEqual((min(a for a, _ in pairs), max(b for _, b in pairs)), expected)

    def test_evidence_corruption(self):
        for change in ("steps", "runner", "vector", "image"):
            d = deepcopy(self.data)
            if change == "steps":
                d["position"]["series"]["FB110"]["160"]["pipeline"]["normal"][0][1] = 0
            elif change == "runner":
                del d["runner_sha256"]["LS116"]
            elif change == "vector":
                next(iter(d["equal"]["vectors"].values()))[1] ^= 1
            else:
                d["equal_images"]["160"].reverse()
            with self.assertRaises(ValueError):
                study.evaluate(d)
