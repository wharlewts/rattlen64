"""Verify slot-time corrections, matched panel controls and retained residuals."""
from copy import deepcopy
import unittest

import event_replay as replay


class EventTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = replay.read(replay.EVIDENCE)

    def test_paired_results(self):
        result = replay.verify(self.doc)
        self.assertEqual(result["equal"], dict(words=64, steps=68, changed=68))
        self.assertEqual(result["position"], dict(words=0, steps=0, changed=0))
        for key, distance in (("service_total", 712721), ("event_total", 712695)):
            self.assertEqual(result[key], dict(disagreement=198, undecided=2, overlap=9, distance=distance))
        self.assertEqual(result["event"]["LB113"]["distance"], 9460)

    def test_tamper(self):
        for key in ("default", "repeat", "hash", "steps", "stale"):
            d = deepcopy(self.doc)
            delta = d["equal"]["delta"]
            if key == "default":
                delta[0][2] = "default"
            elif key == "repeat":
                delta.append(delta[0])
            elif key == "hash":
                next(iter(d["equal"]["vectors"].values()))[0] ^= 1
            elif key == "steps":
                delta[0][-1] = 0
            else:
                d["frozen"] = "0"*64
            with self.assertRaises(ValueError):
                replay.verify(d)
