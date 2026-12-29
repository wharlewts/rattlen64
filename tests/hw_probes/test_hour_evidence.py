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

    def test_read_order(self):
        from hashlib import sha256
        receipt = hold.read(hold.TRAIN / "read-order.json")
        classes = {"cp": "X F S L SLAD A D M B MB", "rp": "R FR FRSLAD MW", "drain": "W WB"}
        self.assertEqual(set(receipt), {k for variants in classes.values() for k in variants.split()})
        for label, names in classes.items():
            data = hold.read(hold.TRAIN / (label + "-first.json"))
            runs = data["runs"]
            self.assertEqual(len(runs), 78)
            for index, phase in enumerate(hold.PHASES):
                rows = [[r["block"], r["image"], r["digest"], r["predictions"][index],
                         r["steps"][index], r["errors"][index]] for r in runs]
                sha = sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
                for variant in names.split():
                    record = receipt[variant]
                    self.assertEqual(set(record["by_phase"]), {"3", "6"})
                    item = record if phase == 0 else record["by_phase"][str(phase)]
                    self.assertEqual(item["matches"], label)
                    self.assertEqual(item["receipt"], sha)
                    self.assertRegex(item["runner_sha256"], "^[0-9a-f]{64}$")

    def test_matched_logs(self):
        import csv
        from collections import Counter
        with (hold.TRAIN / "matched-jobs.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 336)
        self.assertEqual(len({r["job"] for r in rows}), 336)
        self.assertEqual(len({r["image"] for r in rows}), 168)
        for r in rows:
            self.assertEqual(r["original_sha256"], r["framed_sha256"])
            if r["job"].endswith("-default"):
                self.assertEqual(r["framed_sha256"], r["drain_sha256"])
                self.assertEqual((r["framed_result"], r["drain_result"]), ("pass", "pass"))
        self.assertEqual(sum(r["framed_sha256"] != r["drain_sha256"] for r in rows), 59)
        for name in ("framed_result", "drain_result"):
            self.assertEqual(Counter(r[name] for r in rows),
                             {"pass": 256, "run.FailedObservation": 40, "ValueError": 40})
