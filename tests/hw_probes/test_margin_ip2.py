"""Static margin geometry, one-word rejection and offline campaign replay."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import unittest

import check_margin
import margin_ip2 as study
import test_campaign as prior
from test_evidence import digest

ARCHIVE = Path(__file__).resolve().parents[2] / "docs/validation/hourly-margin.json"


def fixture(changes=()):
    outputs, runs = {}, []
    for index in range(6):
        words = study.EXPECTED.copy()
        for cid in range(2780, 2792):
            for col in range(10):
                words[cid, col] = study.prediction(cid, col)
        for i, key, mask in changes:
            if i == index:
                words[key] ^= mask
        key = digest(words)
        outputs[key] = [[cid, col, study.EXPECTED[cid, col], word]
                        for (cid, col), word in words.items() if study.EXPECTED[cid, col] != word]
        runs.append(dict(silent=index in (1, 2, 5), digest=key))
    return dict(domain="I_boot", reset="warm", memory_bytes=8 << 20, unique_nonces=6,
                blocks={"panel": dict(group=study.GROUP, runs=runs)}, outputs=outputs)


class MarginTests(unittest.TestCase):
    check_block = prior.ArchitectureEvidence.check_block

    def setUp(self):
        self.enterContext(study.registered())

    def test_linked_mutations(self):
        dis = "80000690 <probe_margin>:\n800018e8 <probe_margin_end>:\n"
        image = bytearray(0x1290) + check_margin.KERNEL
        self.assertEqual(check_margin.check_image(dis, image), 0x80000690)
        for pos in range(0x1290, len(image), 4):
            image[pos] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check_margin.check_image(dis, image)
            image[pos] ^= 1
        self.assertEqual(study.campaign.model(study.GROUP), study.EXPECTED)

    def test_addresses_and_words(self):
        baseline = check_margin.check_repeat.KERNEL
        changed = [i for i in range(0, len(baseline), 4) if baseline[i:i+4] != check_margin.KERNEL[i:i+4]]
        self.assertEqual(len(changed), 32)
        expected = dict(A=0x01010602, B=0x01000803, C=0x01010202, D=0x01000c03)
        for i in range(120):
            cid, col = 2780 + i//10, i % 10
            gap, action = study.trial(cid, col)
            offset = 4 * (19 + 6 * (i % 40))
            insn, = struct.unpack_from(">I", check_margin.KERNEL, offset)
            self.assertEqual(insn >> 16, 0x24b0)
            self.assertEqual(0x8000188c - 0x80001740 - (insn & 0xffff), 4 * (gap - 2))
            tag = study.original.BLOCKS[(cid-2780) % 4][col]
            if tag == "-":
                self.assertEqual((gap, action), study.original.trial(cid-280, col))
                self.assertNotIn(offset, changed)
            else:
                self.assertEqual(study.prediction(cid, col), expected[tag])
                self.assertIn(offset, changed)

    def test_symmetric_splits(self):
        result = study.score(fixture())
        for split in ("primary", "held"):
            self.assertEqual(result[split]["valid"], dict.fromkeys("ABCD", 72))
            self.assertEqual(result[split]["model_failures"], 162)
            self.assertEqual(result[split]["verdict"], "no counterexample observed")
        self.assertEqual([c["split"] for r in result["rows"] for c in r["cycles"]],
                         ["primary", "held"] * 9)

    def test_each_counterexample(self):
        for n in range(120):
            key = 2780 + n//10, n % 10
            if key[1] in (2, 7):
                continue
            result = study.score(fixture([(0, key, 0x400)]))
            split = "held" if 40 <= n < 80 else "primary"
            self.assertEqual(result[split]["counterexamples"], 1)
            self.assertEqual(result["total"]["verdict"], "rejected")

    def test_context_and_control(self):
        changes = [(3, (2780, 1), 1), (4, (2781, 2), 0x400)]
        result = study.score(fixture(changes))["total"]
        self.assertEqual(result["verdict"], "incomplete")
        self.assertEqual((result["context_failures"], result["control_failures"]), (1, 1))
        changes.append((5, (2788, 3), 0x400))
        self.assertEqual(study.score(fixture(changes))["total"]["verdict"], "rejected")
        with self.assertRaises(ValueError):
            study.score(fixture([(2, (2792, 0), 1)]))
        report = fixture()
        next(iter(report["outputs"].values()))[0][3] ^= 1
        with self.assertRaises(ValueError):
            study.score(report)

    def test_warm_archive(self):
        data = json.loads(ARCHIVE.read_bytes())
        self.assertEqual(data["controller_inputs"], "none")
        block, = data["blocks"].values()
        self.assertEqual(set(data["outputs"]), {row["digest"] for row in block["runs"]})
        receipts = data["model"]
        self.assertEqual(len(receipts), 4)
        self.assertEqual({(m["profile"], m["pipeline"]) for m in receipts},
                         {(name, mode) for name in ("next_margin", "next_margin-silent")
                          for mode in (False, True)})
        images = {m["rom_sha256"]: m["profile"] for m in receipts}
        self.assertEqual(len(images), 2)
        for m in receipts:
            self.assertEqual((m["reset"], m["domain"], m["memory_bytes"], m["controllers"]),
                             ("warm", "I_boot", 8 << 20, "none"))
            self.assertTrue(m["discovery"] and 0 < m["steps"] <= m["max_steps"] == 50_000_000)
            self.assertEqual(m["records"], 121)
            self.assertRegex(m["runner_sha256"], r"^[a-f0-9]{64}$")
            self.assertRegex(m["rom_sha256"], r"^[a-f0-9]{64}$")
        self.check_block(block, data["outputs"], images)
        self.assertEqual(data["scores"], study.score(data))

    def test_first_margin_source(self):
        data = json.loads(ARCHIVE.read_bytes())
        block = data["blocks"]["next_margin"]
        self.assertEqual(block["rom_sha256"], [
            "10e5de89186b668c3d2af75b4c2c47a91ead8aa2359ffe3be9779c6d645d8dab",
            "7d696d5ded8d44277891966d6bea166bab34c96180629765591cbc18971e2a85"])
        self.assertEqual(sha256(check_margin.KERNEL).hexdigest(),
                         "0c90869f234247db85126b2c3834a244df8cfc67fb331c6858a70fd5696e72ce")
        self.assertEqual({m["runner_sha256"] for m in data["model"]},
                         {"951c26368b4a9e90752ceac8f6de8bbe5f5f905782a2e20b522ac1cffea7c5f2"})
        reference = json.loads(ARCHIVE.with_name("hourly-repeat.json").read_bytes())
        prior_block = reference["blocks"]["within:repeat"]
        for field in ("capture_commit", "capture_diff"):
            self.assertEqual(block[field], prior_block[field])

    def test_first_margin_outcomes(self):
        data = json.loads(ARCHIVE.read_bytes())
        runs = data["blocks"]["next_margin"]["runs"]
        self.assertEqual([r["silent"] for r in runs], [False, True] * 3)
        self.assertEqual([r["unresolved"] for r in runs], [56, 54, 58, 55, 58, 54])
        self.assertEqual(runs[1]["digest"], runs[5]["digest"])
        self.assertEqual(len(data["outputs"]), 5)
        scores = study.score(data)
        cycles = [c for row in scores["rows"] for c in row["cycles"]]
        self.assertEqual([c["split"] for c in cycles], ["primary", "held"] * 9)
        for split, count, errors, mismatches in (("primary", 72, 6, 168), ("held", 72, 5, 167),
                                                ("total", 144, 11, 335)):
            self.assertEqual(scores[split], dict(verdict="rejected", valid=dict.fromkeys("ABCD", count),
                                                cycles=count // 8, counterexamples=errors,
                                                model_failures=mismatches, context_failures=0,
                                                control_failures=0))
        # Reconstruct the old levels directly, independently of the margin scorer.
        totals, failures = Counter(), []
        for run in runs:
            key = run["digest"]
            words = study.campaign.restore(study.GROUP, key, data["outputs"][key])
            old20 = Counter()
            for (cid, col), word in words.items():
                if cid == 2792:
                    continue
                gap, action = study.trial(cid, col)
                delta = word ^ study.EXPECTED[cid, col]
                self.assertIn(delta, (0, 0x400))
                totals[gap] += 1
                if gap == 20:
                    if delta:
                        old20[action] += 1
                else:
                    self.assertEqual(delta, 0x400 if gap in (16, 17) else 0)
            failures.append((old20[2], old20[3]))
        self.assertEqual(totals, {16: 36, 17: 288, 18: 36, 19: 36, 20: 288, 24: 36})
        self.assertEqual(failures, [(0, 2), (0, 0), (3, 1), (0, 1), (2, 2), (0, 0)])
