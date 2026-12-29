"""Rebuild geometry scores independently from repeated archived samples."""
from copy import deepcopy
from itertools import product
import json
import unittest

import geometry_replay as replay


def synthetic():
    """Exercise runner slots with archived words. These are test fixtures only."""
    archive = json.loads((replay.ROOT / "hourly-iso.json").read_text())
    reports = []
    for runner in replay.RUNNERS.values():
        for span in ("160", "240"):
            report = deepcopy(archive[span]["model"])
            for profiles in report["profiles"].values():
                for row in profiles.values():
                    row["runner_sha256"] = runner
                    row["private_note"] = "/local/private"
            reports.append(report)
    return reports


def bounds(rows, cpu):
    positions = {2: (2, 5, 3, 4), 3: (13, 10, 12, 11)}[cpu]
    cells = [[r["visits"][idx][3] for r in rows] for idx in positions]
    metrics = [(a-b, c-d, a-b-c+d) for a, b, c, d in product(*cells)]
    return [[min(seq), max(seq)] for seq in zip(*metrics)]


class TestReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.images, cls.hardware = replay.references()

    def score(self, inputs):
        evidence = replay.reduce_inputs(inputs, self.images)
        return replay.rebuild(evidence, self.images, self.hardware)

    def test_cells(self):
        inputs = synthetic()
        result = self.score(inputs)
        replay.verify(result)
        text = json.dumps(result)
        for fragment in ("/local", "private_note", "nonce"):
            self.assertNotIn(fragment, text)
        for i, variant in enumerate(("bin-warm", "drain-0")):
            score = result["scores"][variant]
            self.assertEqual(len(score["cells"]), 8)
            for cell in score["cells"]:
                span, bank = str(cell["span"]), cell["cpu_bank"]
                name = "next_viiso" + span
                silent = cell["observer"] == "silent"
                report = inputs[2*i+int(span == "240")]
                profile = report["profiles"]["pipeline"][name + ("-silent" if silent else "")]
                model = bounds(profile["samples"], bank)
                self.assertEqual(model, cell["bounds"])
                for visit, lab in self.hardware.items():
                    raw = lab[span]["samples"]
                    physical = bounds(raw[3:] if silent else raw[:3], bank)
                    gaps = []
                    for (a, b), (c, d) in zip(model, physical, strict=True):
                        gaps.append(min(0, b-c) + max(0, a-d))
                    self.assertEqual(cell["visits"][visit]["gaps"], gaps)
                    self.assertEqual(cell["visits"][visit]["interaction_bounds"], physical[2])
            for summary in score["totals"].values():
                self.assertEqual(summary["verdict_mismatches"], 8)
                self.assertEqual(summary["disjoint"]["interaction"], 8)
                self.assertEqual(summary["invalid"], 0)

    def test_scope(self):
        for key, value in (("mode", "default"), ("rom_sha256", "0"*64), ("reset", "cold"),
                           ("runner_sha256", "f"*64), ("controllers", "pad"), ("discovery", 1)):
            inputs = synthetic()
            inputs[2]["profiles"]["pipeline"]["next_viiso160"][key] = value
            with self.assertRaises(ValueError):
                self.score(inputs)
        inputs = synthetic()
        with self.assertRaises(ValueError):
            self.score(inputs[2:]+inputs[:2])
        inputs[0]["unique_nonces"] = 11
        with self.assertRaises(ValueError):
            self.score(inputs)

    def test_inputs(self):
        for bad in ("sample", "score", "length", "steps"):
            data = synthetic()
            profile = data[3]["profiles"]["pipeline"]["next_viiso240-silent"]
            if bad == "sample":
                profile["samples"][1]["visits"][2][3] += 1
            elif bad == "score":
                profile["contrasts"][1]["interaction"]["paired"][2] += 1
            elif bad == "length":
                profile["samples"].pop()
            else:
                profile["samples"][0]["steps"] = 50_000_001
            with self.assertRaises(ValueError):
                self.score(data)

    def test_controls(self):
        data = synthetic()
        profile = data[0]["profiles"]["pipeline"]["next_viiso160"]
        samples = profile["samples"]
        row = samples[0]
        raw = row["header"] + sum(row["visits"], []) + row["restore"]
        raw[-1] = 1
        study = replay.STUDIES["160"]
        samples[0] = dict(steps=row["steps"], **replay.decode_words(study, raw, "pipeline"))
        profile["contrasts"] = replay.contrast(study, samples)
        score = self.score(data)["scores"]["bin-warm"]
        self.assertEqual(score["controls"]["160"]["pipeline"]["normal"], [1, 0, 0])
        for summary in score["totals"].values():
            self.assertEqual(summary["invalid"], 2)
            self.assertEqual(summary["undecided"], 2)
            self.assertEqual(summary["verdict_mismatches"], 6)
            self.assertEqual(summary["disjoint"]["interaction"], 6)

    def test_verify(self):
        report = self.score(synthetic())
        for bad in ("vector", "count", "extra", "pair"):
            edited = deepcopy(report)
            if bad == "vector":
                next(iter(edited["evidence"]["vectors"].values()))[-1] ^= 1
            elif bad == "count":
                edited["scores"]["drain-0"]["totals"]["hourly-iso"]["verdict_mismatches"] -= 1
            elif bad == "extra":
                edited["external"] = "/private"
            else:
                edited["rom_sha256"]["160"].reverse()
            with self.assertRaises(ValueError):
                replay.verify(edited)

    def test_window_diagnostics(self):
        path = replay.ROOT.parents[1] / "tools/timing_candidate/windows.json"
        report = json.loads(path.read_bytes())
        replay.verify(report, replay.WINDOWS)
        with self.assertRaises(ValueError):
            replay.verify(report)
        for name, expected in (("width", (0, 0)), ("span", (6, 1))):
            score = report["scores"][name]
            for visit, row in score["totals"].items():
                self.assertEqual((row["verdict_mismatches"], row["undecided"]), expected)
                self.assertEqual((row["cells"], row["invalid"]), (8, 0))
                self.assertEqual(row["disjoint"], dict(wide=8, narrow=8, interaction=8))
                if name == "width":
                    for cell in score["cells"]:
                        gap = cell["visits"][visit]["gaps"][2]
                        self.assertTrue(gap > 0 if cell["span"] == 160 else gap < 0)

    def test_interval_edges(self):
        a = dict(verdict="unresolved", bounds=[-300, 400])
        for lo, hi, gap in ((400, 500, 0), (401, 500, -1), (-500, -302, 2), (-100, 100, 0)):
            self.assertEqual(replay.difference(a, dict(verdict="positive", bounds=[lo, hi])), gap)
        self.assertIsNone(replay.difference(a, dict(verdict="invalid controls")))


if __name__ == "__main__":
    unittest.main()
