"""Rebuild phase residuals against independent measured words."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

import campaign
import hourly
import margin_ip2
from phase_replay import scores
import tail_ip2
import viiso


def measured():
    blocks = {}
    for panel in ("visits", "repeat", "repeat2", "margin", "tail"):
        data = json.loads((hourly.DATA / f"hourly-{panel}.json").read_bytes())
        for label, block in data["blocks"].items():
            if label == "next_margin":
                label = "side:margin"
            for i, leg in enumerate(block["runs"]):
                key = leg["digest"]
                words = campaign.restore(block["group"], key, data["outputs"][key])
                blocks[label, i] = (block["group"], block["rom_sha256"][int(leg["silent"])],
                                    key, words, leg["unresolved"])
    return blocks


class PhaseReplay(unittest.TestCase):
    def test_actual_phase_predictions(self):
        path = hourly.DATA.parents[1] / "tools/timing_candidate"
        with margin_ip2.registered(), tail_ip2.registered():
            samples = measured()
            for name, total in (("cp-first", [498, 648, 260, 227, 39]),
                                ("rp-first", [602, 306, 342, 238, 121]),
                                ("drain-first", [442, 640, 236, 236, 67])):
                report = json.loads((path / (name + ".json")).read_bytes())
                self.assertEqual(len(set(report["runners"])), 3)
                self.assertEqual(len(report["runs"]), 78)
                used, totals = set(), [0]*5
                for i, row in enumerate(report["runs"]):
                    key = row["block"], i % 6
                    group, image, digest, words, count = samples[key]
                    self.assertNotIn(key, used)
                    used.add(key)
                    self.assertEqual((image, digest, count), (row["image"], row["digest"], row["immediate"]))
                    predictions = []
                    for sig in row["predictions"]:
                        delta = report["predictions"][sig]
                        packed = json.dumps(delta, separators=(",", ":")).encode()
                        self.assertEqual(sig, sha256(packed).hexdigest())
                        pred = campaign.model(group)
                        campaign.apply_changes(pred, delta)
                        predictions.append(pred)
                    result = scores(words, predictions)
                    self.assertEqual(result, {k: row[k] for k in result})
                    self.assertEqual(len(row["steps"]), 3)
                    self.assertTrue(all(0 < n <= 50_000_000 for n in row["steps"]))
                    vs = row["errors"] + [row["best_fixed"], row["outside_union"]]
                    totals = [a+b for a,b in zip(totals, vs, strict=True)]
                self.assertEqual(totals, total)
                self.assertEqual(sum(r["immediate"] for r in report["runs"]), 3470)

    def test_visits(self):
        data = json.loads((hourly.DATA / "hourly-visits.json").read_bytes())
        with (hourly.DATA / "hourly-matched.csv").open() as f:
            matched = list(csv.DictReader(f))
        rows = list(hourly.report(data))
        self.assertEqual(len(rows), 72)
        self.assertEqual(data["unique_nonces"], 72)
        for row, other in zip(rows, matched, strict=True):
            self.assertEqual((row["block"], row["run"], row["immediate"]),
                             (other["block"], int(other["run"]), int(other["unresolved"])))
            self.assertEqual(row["context"], 0)
            self.assertEqual(row["silent"], (row["run"] % 2 == 1) == row["block"].startswith("h2:"))
            for k in ("default_steps", "pipeline_steps"):
                self.assertTrue(0 < int(other[k]) <= 50_000_000)

    def test_geometry(self):
        data = json.loads((hourly.DATA / "hourly-geometry.json").read_bytes())
        for span, samples in data.items():
            self.assertEqual(samples["outcome"], "prediction supported")
            self.assertEqual(len(samples["samples"]), 6)
            for k, v in viiso.summarize(viiso.STUDIES[span], samples["samples"]).items():
                self.assertEqual(v, samples[k])
