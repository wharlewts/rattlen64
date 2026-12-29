"""Reconstruct the held visit and serialized SI model scores."""
import json
import unittest

import advance
import hourly
import phase_holdout as hold


class HourEvidence(unittest.TestCase):
    def test_third_visit(self):
        report = hold.score(hold.read(hold.TRAIN / "third.json"),
                            hold.read(hourly.DATA / "hourly-visits.json"), hold.training())
        self.assertEqual(json.loads(json.dumps(report)), hold.read(hold.TRAIN / "third-score.json"))
        self.assertEqual((report["phase"], report["resets"], report["words"],
                          report["errors"], report["unresolved"]), (0, 24, 2544, 130, 130))
        self.assertEqual(report["panels"]["sled"]["reserved_errors"], 0)
        self.assertEqual(report["panels"]["sled"]["reserved_words"], 144)

    def test_advance(self):
        runs = json.loads((hourly.DATA / "advance-model.json").read_bytes())
        self.assertEqual(set(runs), {"next_advance", "next_advance-silent"})
        self.assertEqual(len({r["rom_sha256"] for r in runs.values()}), 2)
        for name, row in runs.items():
            self.assertEqual((row["profile"], row["reset"], row["domain"], row["memory_bytes"],
                              row["controller_inputs"]), (name, "warm", "I_boot", 8 << 20, "none"))
            self.assertTrue(row["pipeline"] and row["valid"])
            for k in ("steps", "primer_steps"):
                self.assertTrue(0 < row[k] <= row["max_steps"] == 50_000_000)
            for key, val in advance.diagnose(row["words"]).items():
                self.assertEqual(row[key], val)
            self.assertEqual(row["matches"], ["base"])
