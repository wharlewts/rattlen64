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

    def test_release(self):
        with (hourly.DATA / "hourly-release.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len({r["sha256"] for r in rows}), 164)
        # The two independent campaigns used fresh host nonces.
        common = [r for r in rows if "terminal" not in r["profile"]]
        keys = ("build", "profile", "sha256", "records", "words_sha256")
        for earlier, later in zip(self.images, common, strict=True):
            self.assertEqual([earlier[k] for k in keys], [later[k] for k in keys])
        self.assertEqual(sum(int(r["records"]) for r in rows if r["build"] == "build"), 4307 * 2)
        for r in rows:
            self.assertEqual(digest(campaign.model(r["profile"].removesuffix("-silent"))),
                             r["words_sha256"])
            for mode in ("default", "pipeline"):
                self.assertTrue(0 < int(r[mode + "_steps"]) <= 50_000_000)

    def test_terminal(self):
        import terminal

        with (hourly.DATA / "hourly-release.csv").open() as stream:
            self.images = list(csv.DictReader(stream))
        data = self.evidence("terminal")
        block = data["blocks"]["term:terminal"]
        self.assertEqual([r["unresolved"] for r in block["runs"]], [42]*6)
        self.assertEqual(block["varying"], [])
        for words in hourly.post.read_block(data, block):
            result = terminal.diagnose(words)
            self.assertTrue(result["recovered"] and result["bracketed"])
            for label in ("short", "reserved"):
                self.assertTrue(result[label]["delayed"] and result[label]["same_windows"])
            for case, row in result["windows"].items():
                self.assertEqual(row["first_end"], "after1024" if case < 2623 else "after1280")
                self.assertEqual(row["first_irq"], "after2048")

    def test_alignment(self):
        import align_ip2

        data = json.loads((hourly.DATA / "hourly-align.json").read_text())
        models = data["model"]
        self.assertEqual(len(models), 12)
        self.assertEqual(len({(m["rom_sha256"], m["pipeline"]) for m in models}), 12)
        for m in models:
            self.assertEqual((m["domain"], m["reset"], m["memory_bytes"], m["controllers"], m["records"]),
                             ("I_boot", "warm", 8 << 20, "none", 121))
            self.assertTrue(0 < m["steps"] <= m["max_steps"] == 50_000_000)
        images = {r["rom_sha256"]: r["profile"] for r in models}
        with align_ip2.registered():
            for block in data["blocks"].values():
                self.check_block(block, data["outputs"], images)
            scores = align_ip2.score(data, range(3))
        self.assertEqual(data["scores"], json.loads(json.dumps(scores)))
        for pad, errors in [(1, [12, 281]), (2, [10, 275])]:
            counts = [r["comparison"]["counts"] for r in scores if r["pad"] == pad]
            self.assertEqual(len(counts), 6)
            self.assertEqual([sum(r[k] for r in counts) for k in ("by_gap", "by_target")], errors)

    def test_observer(self):
        import observer_ip2

        data = json.loads((hourly.DATA / "hourly-observer.json").read_text())
        self.assertEqual(data["controller_inputs"], "none")
        images = {m["rom_sha256"]: m["profile"] for m in data["model"]}
        self.assertEqual(len(images), 2)
        self.assertEqual(len({(m["rom_sha256"], m["pipeline"]) for m in data["model"]}), 4)
        for row in data["model"]:
            self.assertEqual((row["reset"], row["domain"], row["records"]), ("warm", "I_boot", 121))
            self.assertTrue(0 < row["steps"] <= row["max_steps"] == 50_000_000)
        with observer_ip2.registered():
            self.check_block(data["blocks"]["next_observer"], data["outputs"], images)
            scores = observer_ip2.score(data)
        self.assertEqual(data["scores"], json.loads(json.dumps(scores)))
        self.assertFalse(scores["advance"])
        self.assertTrue(all(r["valid"] for r in scores["rows"]))

    def test_early_ack(self):
        import earlyack

        with (hourly.DATA / "hourly-ack.csv").open() as stream:
            self.images = list(csv.DictReader(stream))
        self.assertEqual(len({r["sha256"] for r in self.images}), 168)
        self.assertEqual(sum(int(r["records"]) for r in self.images if r["build"] == "build"), 4432 * 2)
        for r in self.images:
            self.assertEqual(digest(campaign.model(r["profile"].removesuffix("-silent"))), r["words_sha256"])
            for mode in ("default", "pipeline"):
                self.assertTrue(0 < int(r[mode + "_steps"]) <= 50_000_000)
        data = self.evidence("earlyack")
        block = data["blocks"]["early:earlyack"]
        self.assertEqual([r["unresolved"] for r in block["runs"]], [50]*6)
        self.assertEqual(block["varying"], [])
        for words in hourly.post.read_block(data, block):
            result = earlyack.diagnose(words)
            self.assertTrue(result["recovered"] and result["bracketed"])
            for key in ("short", "reserved"):
                self.assertTrue(result[key]["eligible"] and result[key]["later_irq"])
            for w in result["windows"].values():
                self.assertEqual(w["first_later"], "after2048")
