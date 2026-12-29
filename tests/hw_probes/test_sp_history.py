"""Independent checks of archived SP history accounting."""
import unittest

import sp_history as sp


class History(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = sp.load()
        cls.results = sp.analyze(cls.runs)

    def test_no_wrap_or_target_leak(self):
        self.assertEqual(sp.suffix("AACAAZ", 2, 5), 2)
        self.assertEqual(sp.suffix("ABABAB", 0, 4), 0)
        self.assertEqual(sp.suffix("ABCAXC", 2, 5), 0)

    def test_invalid_words_fail_closed(self):
        panel = sp.repeat_ip2
        words = dict(panel.EXPECTED)
        for key in words:
            if key[0] < 2512 and panel.trial(*key)[0] == 16:
                words[key] ^= sp.IP2
        self.assertEqual(len(sp.trace(panel, words)), 120)
        for key, bit in [((2512, 0), 1), ((2500, 2), sp.IP2), ((2500, 1), 1)]:
            with self.assertRaises(ValueError):
                sp.trace(panel, {**words, key: words[key] ^ bit})
        del words[2500, 0]
        with self.assertRaises(ValueError):
            sp.trace(panel, words)

    def test_inventory(self):
        self.assertEqual(len(self.results["images"]), 6)
        self.assertEqual(self.results["affected"], 19)
        self.assertEqual(self.results["immediate"], 1068)
        gaps = self.results["gaps"]
        self.assertEqual([(gaps[g]["targets"], gaps[g]["old"], gaps[g]["ack"], gaps[g]["assert"])
                          for g in range(17, 23)],
                         [(288, 288, 0, 0), (576, 562, 0, 0), (576, 17, 9, 8),
                          (288, 11, 5, 6), (576, 8, 2, 6), (576, 2, 0, 2)])
        self.assertEqual({k: v["misses"] for k, v in self.results["splits"].items()},
                         dict(normal=26, silent=12, first=21, second=17, cycle1=11, cycle2=9, cycle3=18))
        self.assertEqual(self.results["paired"], dict(control_pairs=360, control_conflicts=0,
                         target_pairs=1440, target_conflicts=48, shared_any=36, shared_both=2))

    def test_distinct_pairs_and_events(self):
        fields = ("available", "matched", "conflicts", "shared_pairs", "matched_misses")
        self.assertEqual([tuple(self.results["history"][n][k] for k in fields) for n in (0, 1, 40)],
                         [(2880, 2880, 102, 76, 38), (2820, 2744, 95, 73, 37), (960, 401, 3, 3, 3)])
        ws = self.results["witnesses"]
        self.assertEqual(len(ws), 38)
        self.assertEqual(sum(bool(w["full_prefix_peers"]) for w in ws), 13)
        self.assertEqual([w["full_prefix_peers"] for w in ws if w["prior"] >= 40],
                         [[3], [2, 6], [6]])
        self.assertEqual([(w["block"], w["run"], w["trial"], w["prior"]) for w in ws
                          if w["prior"] >= 40 or not w["prior"]],
                         [("within:repeat", 5, (2508, 6), 46), ("side:margin", 4, (2789, 8), 58),
                          ("t1:tail", 2, (2842, 5), 0), ("t2:tail", 2, (2848, 0), 40)])

    def test_reset_votes(self):
        fields = ("keys", "minimum_errors", "late_minimum", "scored", "vote_errors", "unseen", "tied")
        self.assertEqual([tuple(self.results["models"][n][k] for k in fields) for n in (0, 1, 40, 120)],
                         [(960, 51, 38, 2778, 51, 0, 102), (998, 50, 37, 2748, 53, 38, 94),
                          (1820, 21, 16, 1745, 29, 1109, 26), (2006, 17, 13, 1488, 24, 1372, 20)])
        for label, a, b, n in [("within:repeat", 3, 5, 86), ("side:margin", 2, 4, 98),
                               ("t2:tail", 6, 2, 80)]:
            runs = {r.ordinal: r for r in self.runs if r.label == label}
            self.assertEqual(runs[a].image, runs[b].image)
            self.assertEqual(runs[a].trace[:n], runs[b].trace[:n])
            self.assertEqual(runs[a].trace[n][2] ^ runs[b].trace[n][2], sp.IP2)
            self.assertIn(n, runs[b].misses)


if __name__ == "__main__":
    unittest.main()
