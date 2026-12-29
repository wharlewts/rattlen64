"""Verify the retained SI fixtures and temporal ordering in the post-cycle series."""
from copy import deepcopy
import csv
import json
import unittest

import campaign
import hourly
import marker_study
import si_compare
import test_campaign
from test_evidence import digest


class SerialReplay(unittest.TestCase):
    check_block = test_campaign.ArchitectureEvidence.check_block

    def test_postcycle(self):
        data = json.loads((hourly.DATA / "hourly-si.json").read_text())
        self.assertEqual((data["domain"], data["memory_bytes"], data["reset"], data["unique_nonces"]),
                         ("I_boot", 8 << 20, "warm", 30))
        self.assertEqual(data["order"], ["hist:marker", "hist:markdma"]*6 +
                         ["hist:retained"]*6 + ["hist:siword"]*6 + ["hist:sibits"]*6)
        with (hourly.DATA / "hourly-ack.csv").open() as stream:
            images = {r["sha256"]: r["profile"] for r in csv.DictReader(stream) if r["build"] != "build"}
        self.assertRegex(data["runner_sha256"], r"^[a-f0-9]{64}$")
        clean = deepcopy(data)
        for b in clean["blocks"].values():
            self.check_block(b, clean["outputs"], images)
            self.assertEqual([r["silent"] for r in b["runs"]], [False, True]*3)
            for r in b["runs"]:
                words = campaign.restore(b["group"], r["digest"], clean["outputs"][r["digest"]])
                self.check_predictions(b["group"], words, r.pop("fixtures"))
        order = [dict(block=name, group=clean["blocks"][name]["group"]) for name in clean["order"]]
        self.assertEqual(marker_study.score(order, clean), data["markers"])
        self.assertEqual([r["outcome"] for r in data["markers"]], ["unprimed"] + ["matched"]*11)
        self.assertFalse(any(m["entry_status"] or m["changes"] or m["timeout_at"] for m in data["markers"]))

    def check_predictions(self, group, words, fixtures):
        self.assertEqual(set(fixtures), {"default", "sticky", "pak", "both"})
        for label, result in fixtures.items():
            expected = si_compare.predictions(group, None if label == "default" else label)
            self.assertEqual(digest(expected), result["digest"])
            self.assertEqual(sum(words[k] != expected[k] for k in words), result["errors"])
            for mode in ("default", "pipeline"):
                self.assertTrue(0 < result[mode + "_steps"] <= 50_000_000)
        if group == "next_retained":
            self.assertEqual([fixtures[k]["errors"] for k in ("default", "pak", "sticky", "both")],
                             [2, 0, 24, 22])
        if group in ("next_siword", "next_sibits"):
            self.assertEqual(fixtures["default"]["errors"], 0)
