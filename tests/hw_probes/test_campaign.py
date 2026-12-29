"""Replay reduced warm observations independently of the lab."""
import csv
import json
import unittest
from pathlib import Path

import campaign
from test_evidence import digest

DATA = Path(__file__).resolve().parents[2] / "docs/validation"


class ArchitectureEvidence(unittest.TestCase):
    def test_model(self):
        with (DATA / "architecture-model.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len({r["sha256"] for r in rows}), 148)
        builds = [r for r in rows if r["build"] == "build"]
        self.assertEqual(len(builds), 88)
        self.assertEqual(sum(int(r["records"]) for r in builds), 3819 * 2)
        for r in rows:
            group = r["profile"].removesuffix("-silent")
            words = campaign.model(group)
            self.assertEqual(len(words), int(r["records"]))
            self.assertEqual(digest(words), r["words_sha256"])
            for mode in ("default", "pipeline"):
                self.assertTrue(0 < int(r[mode + "_steps"]) <= 50_000_000)

    def check_block(self, block, outputs, images):
        group = block["group"]
        patch = block.get("original_predictions", [])
        if not patch:
            self.assertEqual([images[h] for h in block["rom_sha256"]],
                             [group, group + "-silent"])
        self.assertRegex(block["capture_commit"], r"^[a-f0-9]{40}$")
        self.assertRegex(block["capture_diff"], r"^[a-f0-9]{64}$")
        runs = block["runs"]
        self.assertEqual(len(runs), 6)
        self.assertEqual(sum(r["silent"] for r in runs), 3)
        samples = []
        for run in runs:
            self.assertIn(run["frame"], ("720x480", "720x240"))
            key = run["digest"]
            self.assertEqual(run["unresolved"], len(outputs[key]))
            samples.append(campaign.restore(group, key, outputs[key], patch))
        varying = [list(k) for k in samples[0] if len({s[k] for s in samples}) > 1]
        self.assertEqual(sorted(block["varying"]), sorted(varying))

    def test_observations(self):
        with (DATA / "architecture-model.csv").open() as stream:
            images = {r["sha256"]: r["profile"] for r in csv.DictReader(stream)}
        for stage in ("initial", "repeat"):
            report = json.loads((DATA / f"architecture-{stage}.json").read_text())
            self.assertEqual((report["domain"], report["reset"], report["memory_bytes"],
                              report["controller_inputs"]), ("I_boot", "warm", 8 << 20, "none"))
            blocks = report["blocks"]
            self.assertEqual(report["unique_nonces"], 6 * len(blocks))
            self.assertEqual(set(report["outputs"]),
                             {r["digest"] for b in blocks.values() for r in b["runs"]})
            for label, block in blocks.items():
                with self.subTest(stage=stage, label=label):
                    self.check_block(block, report["outputs"], images)

    def test_frozen_predictions(self):
        import order
        import post_study

        data = json.loads((DATA / "architecture-initial.json").read_text())
        frozen = json.loads((DATA / "architecture-freeze.json").read_text())
        self.assertEqual(post_study.freeze(data), frozen)
        held = [r for r in post_study.report(data, frozen) if r["panel"] == "held"]
        self.assertEqual([r["conditional_errors"] for r in held], [0] * 6)
        shared = [r for r in post_study.report(data, frozen) if r["panel"] == "shared"]
        self.assertEqual([r["conditional_errors"] for r in shared], [1, 2, 2, 1, 2, 2])
        repeat = json.loads((DATA / "architecture-repeat.json").read_text())
        for words in post_study.read_block(repeat, repeat["blocks"]["order"]):
            self.assertEqual(order.score(words)["time_errors"], 0)
            self.assertEqual(order.score(words, held=True)["read_errors"], 10)
            self.assertEqual(order.score(words, held=True)["trials"], 84)

    def test_audio_classification(self):
        rows = json.loads((DATA / "architecture-audio.json").read_text())
        self.assertEqual(len(rows), 30)
        self.assertEqual(sum("error" in r for r in rows.values()), 3)
        for name, row in rows.items():
            self.assertRegex(row["pcm_sha256"], r"^[a-f0-9]{64}$")
            if "error" in row:
                self.assertIn("blind", name)
                continue
            if "latch" in name:
                for ch in row["channels"]:
                    self.assertEqual([v[1] for v in ch[:4]], [1000, 2000, 2000, 1000])
                    self.assertEqual(len(ch), 6)
                    for v in ch[4:]:
                        self.assertIn(v, ("short payload", "ambiguous payload"))
                continue
            expected = [2, 1, 1, 1, 2, 2] if "blind" in name else [1, 2, 2, 1]
            self.assertEqual(row["payload_hz"], [1000 * f for f in expected])
            for side in ("left", "right"):
                self.assertEqual([v[1] for v in row[side]], row["payload_hz"])

    def test_visit_scoring(self):
        import spaced

        initial, repeat, frozen = [json.loads((DATA / f"architecture-{s}.json").read_text())
                                   for s in ("initial", "repeat", "freeze")]
        list(spaced.evaluate(initial, repeat, frozen))
        with self.assertRaises(ValueError):
            spaced.score(repeat, frozen, 1)
        # Reversing adjacent acquisition order separates the hypotheses.
        block = repeat["blocks"]["v1:post"]
        simulated = {"blocks": {"v2:post": block}, "outputs": repeat["outputs"]}
        with self.assertRaises(ValueError):
            spaced.score(simulated, frozen, 2)
        block["runs"].reverse()
        result = spaced.score(simulated, frozen, 2)
        self.assertEqual(result["errors"], dict(frozen=6, logging=0, position=12, both=6))

    def test_vi_measurements(self):
        import vibank

        data = json.loads((DATA / "architecture-vi.json").read_text())
        for study in (vibank.EARLY, vibank.MID):
            pair = data[study.group]
            lab = pair["hardware"]
            self.assertEqual(len(lab["samples"]), 6)
            self.assertEqual(len(lab["varying"]), 16)
            self.assertEqual(pair["model"]["unique_nonces"], 12)
            for index, variant in enumerate(("normal", "silent")):
                name = study.group + ("-silent" if index else "")
                for mode in ("hardware", "pipeline", "default"):
                    if mode == "hardware":
                        samples = lab["samples"][index*3:index*3+3]
                        contrasts = lab[variant]
                    else:
                        result = pair["model"]["profiles"][mode][name]
                        self.assertEqual(result["rom_sha256"], lab["rom_sha256"][index])
                        samples, contrasts = result["samples"], result["contrasts"]
                    self.assertEqual(len(samples), 3)
                    for row in samples:
                        words = row["header"] + sum(row["visits"], []) + row["restore"]
                        decoded = vibank.decode_words(words, mode, study)
                        self.assertEqual(decoded["failures"], [])
                        self.assertEqual(decoded["digest"], row["digest"])
                    if mode != "default":
                        self.assertEqual(vibank.contrast(samples, study), contrasts)
                        verdict = "same slower" if mode == "hardware" else "inside band"
                        self.assertEqual([r["verdict"] for r in contrasts], [verdict]*4)

    def test_retained_si(self):
        import marker_study
        import post_study
        import retained

        report = json.loads((DATA / "architecture-initial.json").read_text())
        blocks = report["blocks"]
        names = ["markdma"]*6 + ["marker"]*6 + ["alternate:markdma", "alternate:marker"]*6
        order = [dict(block=n, group=blocks[n]["group"]) for n in names]
        rows = marker_study.score(order, report)
        self.assertEqual([r["outcome"] for r in rows], ["unprimed"] + ["matched"]*23)
        self.assertTrue(all(r["entry_status"] == 8 and not r["changes"] for r in rows))
        for words in post_study.read_block(report, blocks["retained"]):
            errors = []
            for fixture in (None, "pak", "sticky", "both"):
                errors.append(sum(words[k] != retained.predicted(*k, w, fixture)
                                  for k, w in retained.EXPECTED.items()))
            self.assertEqual(errors, [24, 22, 2, 0])

    def test_device_controls(self):
        import flush
        import offsets
        import post_study

        report = json.loads((DATA / "architecture-initial.json").read_text())
        for label in ("nested", "multi", "queue", "fifo"):
            self.assertTrue(all(r["unresolved"] == 0 for r in report["blocks"][label]["runs"]))
        for words in post_study.read_block(report, report["blocks"]["flush"]):
            evidence = flush.diagnose(words)
            self.assertTrue(all(evidence[k] for k in ("controls", "recovered", "bracketed")))
        observations = post_study.read_block(report, report["blocks"]["offsets"])
        self.assertEqual([offsets.score(r)["h1_errors"] for r in observations], [9, 7, 9, 10, 10, 8])

    def test_model_replay(self):
        with (DATA / "architecture-model.csv").open() as stream:
            expected = {(r["sha256"], mode): int(r[mode + "_steps"])
                        for r in csv.DictReader(stream) for mode in ("default", "pipeline")}
        with (DATA / "architecture-model-replay.csv").open() as stream:
            replay = list(csv.DictReader(stream))
        nonces = set()
        for r in replay:
            self.assertEqual(expected.pop((r["sha256"], r["mode"])), int(r["old_steps"]))
            self.assertEqual(r["old_steps"], r["new_with_old"])
            self.assertEqual(r["new_steps"], r["old_with_new"])
            self.assertTrue(0 < int(r["new_steps"]) <= 50_000_000)
            for name in ("old_model_nonce", "new_model_nonce"):
                self.assertRegex(r[name], "^[a-f0-9]{16}$")
                self.assertNotIn(r[name], nonces)
                self.assertNotEqual(int(r[name], 16), 0)
                nonces.add(r[name])
        self.assertFalse(expected)
        self.assertEqual(len(nonces), 592)

    def test_matched_model_inputs(self):
        with (DATA / "architecture-model.csv").open() as stream:
            expected = {r["sha256"]: r["words_sha256"] for r in csv.DictReader(stream)}
        blocks = {}
        for suffix in ("initial", "repeat"):
            doc = json.loads((DATA / f"architecture-{suffix}.json").read_text())
            blocks.update({k: b for k, b in doc["blocks"].items() if "original_predictions" not in b})
        keys = {(k, n) for k in blocks for n in range(1, 7)}
        self.assertEqual(len(keys), 252)
        with (DATA / "architecture-matched.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        for r in rows:
            k, n = r["block"], int(r["run"])
            keys.remove((k, n))
            b = blocks[k]
            run = b["runs"][n-1]
            image = b["rom_sha256"][int(run["silent"])]
            self.assertEqual(r["model_words_sha256"], expected[image])
            self.assertEqual(int(r["unresolved"]), run["unresolved"])
            self.assertEqual(run["digest"] == expected[image], run["unresolved"] == 0)
            for mode in ("default", "pipeline"):
                self.assertTrue(0 < int(r[mode + "_steps"]) <= 50_000_000)
        self.assertFalse(keys)
        self.assertEqual(sum(int(r["unresolved"]) for r in rows), 6011)

    def test_post_power_cycle(self):
        import post_study

        original = json.loads((DATA / "architecture-initial.json").read_text())
        frozen = json.loads((DATA / "architecture-freeze.json").read_text())
        self.assertEqual(post_study.freeze(original), frozen)
        report = json.loads((DATA / "architecture-restart.json").read_text())
        self.assertEqual((report["series"], report["reset"], report["domain"],
                          report["memory_bytes"], report["controller_inputs"]),
                         ("post-power-cycle", "warm", "I_boot", 8 << 20, "none"))
        self.assertEqual(report["qualification"], {"warm": {"self": True, "bad": True, "self-cp": True}})
        self.assertEqual(report["unique_nonces"], 24)
        self.assertEqual(list(report["blocks"]), ["restart:" + name for name in
                                                ("sled", "post", "cross", "phase")])
        with (DATA / "architecture-model.csv").open() as stream:
            images = {r["sha256"]: r["profile"] for r in csv.DictReader(stream)}
        for label, block in report["blocks"].items():
            first = original["blocks"][label.removeprefix("restart:")]
            self.assertEqual(block["rom_sha256"], first["rom_sha256"])
            self.assertEqual([r["silent"] for r in block["runs"]], [True, False] * 3)
            self.check_block(block, report["outputs"], images)
        scores = list(post_study.report(report, frozen))
        self.assertEqual([r["conditional_errors"] for r in scores if r["panel"] == "held"], [0]*6)
        self.assertEqual([r["conditional_errors"] for r in scores if r["panel"] == "shared"],
                         [1, 0, 0, 0, 0, 0])
        self.assertEqual([r["conditional_errors"] for r in scores if r["panel"] == "repeat"],
                         [2, 2, 1, 0, 1, 1])
        self.assertFalse(any(r["context_errors"] for r in scores))
        phase = report["blocks"]["restart:phase"]
        samples = post_study.read_block(report, phase)
        self.assertEqual([(r[1345, 6], r[1345, 7]) for r in samples], [(0x201, 0x601)] * 6)
