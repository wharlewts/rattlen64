"""Offline checks of the public AI summary and independent event model."""
import json
import unittest

import ai_window as study
import campaign


class AIWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"ai-window.json").read_bytes())

    def test_public_inventory(self):
        self.assertEqual(self.data["ledger"], study.HASH)
        for key, fn in [("plan", "ai-plan.md"), ("patch", "ai-window.patch")]:
            self.assertEqual(self.data[key], study.digest((study.HERE/fn).read_bytes()))
        self.assertEqual(set(self.data["lanes"]), {"overlap", "wait"})
        for lane, series in self.data["lanes"].items():
            self.assertEqual(series["jobs"].keys(), study.jobs().keys())
            self.assertEqual(set(series["runners"]), {"cold", "warm"})
            self.assertEqual(len({v["trace"] for v in series["jobs"].values()}), 8)
            for k, row in series["jobs"].items():
                g = study.profile(k)
                paused = g == "next_paused"
                warm = k.startswith("obs-")
                self.assertTrue(0 < row["steps"] <= 50000000)
                self.assertTrue(0 <= row["primer"] <= 50000000)
                self.assertEqual(row["primer"] > 0, warm)
                self.assertEqual(row["batches"], 144 if paused else 120)
                self.assertRegex(row["trace"], r"^[0-9a-f]{64}$")
                if warm:
                    self.assertEqual(row["rows"], len(campaign.model(g)))
                    self.assertEqual(row["sampled"], 72 if paused else 60)
                    self.assertNotIn("stop", row)
                else:
                    self.assertEqual(row["rows"], 26 if paused else 38)
                    self.assertEqual(row["sampled"], 15 if paused else 17)
                    self.assertEqual(row["stop"], self.data["warm"][g]["changes"][0])
                status = 22 if paused or lane == "wait" else 23
                self.assertEqual(series["windows"][g], [
                    [status, 1 << 30, 37-status], [status+22+paused, 0, 38],
                    [60+int(status == 23), 0 if paused else 4, 38]])

    def test_public_visits(self):
        self.assertEqual(self.data["warm"].keys(), study.AI)
        for group, block in self.data["warm"].items():
            words = campaign.model(group)
            changes = block["changes"]
            self.assertEqual(changes[0][:2], list(study.TARGET[group]))
            self.assertEqual(len(changes), 4 if group == "next_zero" else 18)
            self.assertEqual(len({(c, i) for c, i, _ in changes}), len(changes))
            for c, i, v in changes:
                self.assertNotEqual(words[c, i], v)
                words[c, i] = v
            self.assertEqual(study.visits(group, words), block["visits"])
            by_run = block["visits"]["repeat"]["misses"]
            self.assertEqual(list(map(len, by_run)), [0, 1, 1, 1, 2, 1] if
                             group == "next_zero" else [1, 0, 0, 1, 0, 2])
            for run in by_run:
                for c, i, actual in run:
                    self.assertEqual(actual, words[c, i] + (8 << 3))
                    self.assertEqual(actual & 0xc0000007, words[c, i] & 0xc0000007)

    def test_isolated_edge(self):
        active = [1, 1519, 1, 8, 0, 0, 37, 0, 0, 0]
        self.assertEqual(study.advance(active, 36), [0, 1, 8, 0, 0, 1, 36, 0, 0])
        self.assertEqual(study.advance(active, 37), [0, 0, 0, 0, 8, 38, 37, 0, 1])
        self.assertEqual(study.advance([0]+active[1:], 38), [0, 1, 8, 0, 0, 37, 38, 0, 0])
        for pending in (0, 8):
            queued = [1, 1519, 2, 8, pending, 12, 1, study.PERIOD - 1, 0, 0]
            self.assertEqual(study.advance(queued, 1),
                             [1, int(bool(pending)), pending, 0, 16, 38, 0, 4, 1])

    def test_malformed_trace(self):
        for line in ["AB 1 36 0 0 0 0 0 0 0 0 0 0", "AI 2259", "", "AA 1 2"]:
            with self.assertRaises(ValueError):
                study.parse(line, "next_zero", 100)


if __name__ == "__main__":
    unittest.main()
