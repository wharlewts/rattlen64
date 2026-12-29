"""Reconstruct warm IP2 and DP reports and check paired model receipts."""
import csv
import json
import unittest

import campaign
import hourly
import progress
import repeat_ip2
import swap_ip2
import test_campaign as prior
from test_evidence import digest


class Hourly(unittest.TestCase):
    check_block = prior.ArchitectureEvidence.check_block

    @classmethod
    def setUpClass(cls):
        with (hourly.DATA / "hourly-model.csv").open() as stream:
            cls.images = list(csv.DictReader(stream))

    def test_receipts(self):
        self.assertEqual(len(self.images), 160)
        self.assertEqual(len({r["sha256"] for r in self.images}), len(self.images))
        self.assertEqual(sum(int(r["records"]) for r in self.images if r["build"] == "build"), 4182 * 2)
        for r in self.images:
            words = campaign.model(r["profile"].removesuffix("-silent"))
            self.assertEqual(len(words), int(r["records"]))
            self.assertEqual(digest(words), r["words_sha256"])
            for mode in ("default", "pipeline"):
                self.assertTrue(0 < int(r[mode + "_steps"]) <= 50_000_000)

    def evidence(self, study):
        data = json.loads((hourly.DATA / f"hourly-{study}.json").read_text())
        blocks = list(data["blocks"].values())
        self.assertEqual((data["domain"], data["reset"], data["memory_bytes"],
                          data["controller_inputs"]), ("I_boot", "warm", 8 << 20, "none"))
        self.assertEqual(data["unique_nonces"], 6 * len(blocks))
        self.assertEqual(set(data["outputs"]), {r["digest"] for b in blocks for r in b["runs"]})
        for b in blocks:
            self.check_block(b, data["outputs"],
                             {r["sha256"]: r["profile"] for r in self.images if r["build"] != "build"})
        return data

    def test_repeat(self):
        runs = list(repeat_ip2.report(self.evidence("repeat")))
        self.assertEqual([r["held"]["errors"]["later"] for r in runs], [4, 1, 0, 3, 2, 4])
        self.assertEqual([r["held"]["errors"]["schedule"] for r in runs], [4, 1, 0, 7, 2, 4])
        self.assertEqual(sum(any(r["within_reset"][k]["varies"] for k in "CD") for r in runs), 5)
        for r in runs:
            self.assertEqual(r["control"]["errors"]["frozen"], 0)
            self.assertEqual(r["context_failures"], [])

    def test_swap(self):
        runs = list(swap_ip2.report(self.evidence("swap")))
        self.assertEqual([r["separating"] for r in runs], [32, 32, 32, 32, 30, 32])
        self.assertEqual([r["swapped_outcomes"]["gap"] for r in runs], [32, 32, 32, 30, 30, 31])
        self.assertEqual(sum(r["by_restoration"]["stable"].get("slot", 0) for r in runs), 3)
        for r in runs:
            self.assertEqual(r["control"]["errors"]["frozen"], 0)
            self.assertEqual(r["context_failures"], [])

    def test_progress(self):
        data = self.evidence("progress")
        block = data["blocks"]["dp:progress"]
        self.assertEqual([r["unresolved"] for r in block["runs"]], [40]*6)
        for i, words in enumerate(hourly.post.read_block(data, block)):
            result = progress.diagnose(words)
            self.assertTrue(result["recovered"] and result["bracketed"] and result["asynchronous_controls"])
            self.assertFalse(result["set_only_plateau"])
            for case, row in result["windows"].items():
                start = 9 if (i, case) == (2, 2563) else 10
                expected = [(start, 0), (30, 0), (70, 0), (2048, 32), (2048, 32), (2048, 32)]
                self.assertEqual([((c - progress.START)//8, irq) for _, c, irq in row["samples"].values()],
                                 expected)
