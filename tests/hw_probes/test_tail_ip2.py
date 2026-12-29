"""Independent geometry, scoped registration and reversed-order IP2 tests."""
import struct
import unittest

import check_repeat
import check_tail
import margin_ip2
import physical
import run
import tail_ip2 as study
from test_evidence import digest


def fixture(changes=()):
    outputs, blocks = {}, {}
    for label, silent_first in (("forward", False), ("reverse", True)):
        runs = []
        for i in range(6):
            words = study.EXPECTED.copy()
            for cid in range(2840, 2852):
                for col in range(10):
                    words[cid, col] = study.prediction(cid, col)
            for block, index, key, delta in changes:
                if block == label and i == index:
                    words[key] ^= delta
            key = digest(words)
            outputs[key] = [[cid, col, study.EXPECTED[cid, col], word]
                            for (cid, col), word in words.items() if study.EXPECTED[cid, col] != word]
            runs.append(dict(silent=silent_first ^ bool(i % 2), digest=key))
        blocks[label] = dict(group=study.GROUP, runs=runs, capture_commit="a"*40, capture_diff="b"*64,
                             rom_sha256=["1"*64, "2"*64])
    return dict(domain="I_boot", reset="warm", memory_bytes=8 << 20, unique_nonces=12,
                blocks=blocks, outputs=outputs)


class TailTests(unittest.TestCase):
    def test_geometry(self):
        kernel = check_tail.KERNEL
        baseline = check_repeat.KERNEL
        changes = [i for i in range(0, len(kernel), 4) if kernel[i:i+4] != baseline[i:i+4]]
        self.assertEqual(len(changes), 32)
        for slot in range(40):
            cid, col = 2840 + slot//10, slot % 10
            gap, action = study.trial(cid, col)
            offset = 4 * (19 + slot * 6)
            word, = struct.unpack_from(">I", kernel, offset)
            self.assertEqual(word >> 16, 0x24b0)
            target = 0x80001740 + (word & 0xffff)
            self.assertEqual(0x8000188c - target, 4 * (gap - 2))
            if col in (2, 7):
                self.assertNotIn(offset, changes)
                self.assertEqual((gap, action), margin_ip2.trial(cid - 60, col))
                self.assertEqual(study.prediction(cid, col), margin_ip2.prediction(cid - 60, col))
            else:
                self.assertIn(offset, changes)
                self.assertEqual(target, {21: 0x80001840, 22: 0x8000183c}[gap])
                self.assertEqual(study.prediction(cid, col), {2: 0x01010202, 3: 0x01000c03}[action])

    def test_mutations(self):
        dis = "80000690 <probe_tail>:\n800018e8 <probe_tail_end>:\n"
        image = bytearray(0x1290) + check_tail.KERNEL
        self.assertEqual(check_tail.check_image(dis, image), 0x80000690)
        for pos in range(0x1290, len(image), 4):
            image[pos] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check_tail.check_image(dis, image)
            image[pos] ^= 1

    def test_scoped_registration(self):
        original = run.EXPECTED.copy()
        with margin_ip2.registered(), study.registered():
            for panel in (study, margin_ip2):
                cases = physical.cases(panel.GROUP, True)
                self.assertEqual(len(cases), 121)
                self.assertIn(panel.PANEL.name + "_ip2.py", cases[0]["replay_cmd"])
                with self.assertRaises(ValueError):
                    physical.cases(panel.GROUP)
        self.assertEqual(original, run.EXPECTED)
        self.assertNotIn(study.GROUP, physical.CHECKS)

    def test_counts_and_splits(self):
        with study.registered():
            report = fixture()
            result = study.score(report)
            self.assertEqual(result["total"]["valid"], dict.fromkeys("ABCD", 288))
            self.assertEqual(result["total"]["model_failures"], 72)
            for split in ("first", "second", "normal", "silent"):
                self.assertEqual(result[split]["valid"], dict.fromkeys("ABCD", 144))
                self.assertEqual(result[split]["verdict"], "no counterexample observed")
            for label, block in report["blocks"].items():
                single = study.score(report | dict(unique_nonces=6, blocks={label: block}))
                self.assertEqual(single, result["blocks"][label])
                self.assertEqual(single["held"]["valid"], dict.fromkeys("ABCD", 72))

    def test_one_failure_is_enough(self):
        data = fixture([("reverse", 0, (2844, 0), 0x400), ("reverse", 2, (2841, 2), 0x400),
                        ("forward", 4, (2840, 3), 1)])
        with study.registered():
            scores = study.score(data)
        self.assertEqual(scores["total"]["verdict"], "rejected")
        self.assertEqual(scores["total"]["counterexamples"], 1)
        self.assertEqual(scores["silent"]["counterexamples"], 1)
        self.assertEqual(scores["first"]["counterexamples"], 1)
        self.assertEqual(scores["normal"]["verdict"], "incomplete")
        self.assertEqual(scores["blocks"]["reverse"]["held"]["counterexamples"], 1)
        self.assertEqual(scores["blocks"]["reverse"]["total"]["control_failures"], 1)
        self.assertEqual(scores["blocks"]["forward"]["total"]["context_failures"], 1)

    def test_invalid_pair(self):
        with study.registered():
            for field, value in (("capture_diff", "c"*64), ("rom_sha256", ["3"*64, "4"*64]),
                                 ("runs", fixture()["blocks"]["forward"]["runs"])):
                data = fixture()
                data["blocks"]["reverse"][field] = value
                with self.assertRaises(ValueError):
                    study.score(data)
            with self.assertRaises(ValueError):
                study.score(fixture() | dict(unique_nonces=11))
            data = fixture()
            data["blocks"]["reverse"]["runs"][2:4] = data["blocks"]["reverse"]["runs"][3:1:-1]
            with self.assertRaises(ValueError):
                study.score(data)

    def test_warm_opposite_order_archive(self):
        import json
        from pathlib import Path
        path = Path(__file__).resolve().parents[2] / "docs/validation/hourly-tail.json"
        report = json.loads(path.read_bytes())
        self.assertEqual(report["controller_inputs"], "none")
        self.assertEqual(list(report["blocks"]), ["t1:tail", "t2:tail"])
        with study.registered():
            self.assertEqual(study.score(report), report["scores"])
        total = report["scores"]["total"]
        self.assertEqual(total["valid"], dict.fromkeys("ABCD", 288))
        self.assertEqual((total["model_failures"], total["context_failures"],
                          total["control_failures"]), (82, 0, 0))
        for j, (label, b) in enumerate(report["blocks"].items()):
            self.assertEqual([r["silent"] for r in b["runs"]], [bool(j), not j] * 3)
            self.assertEqual(set(b["rom_sha256"]), {r["rom_sha256"] for r in report["model"]})
            grouped = report["scores"]["blocks"][label]
            self.assertEqual([grouped[s]["counterexamples"] for s in ("primary", "held")], [1, 4])
            failures = [e for r in grouped["rows"] for c in r["cycles"] for e in c["counterexamples"]]
            self.assertEqual(sorted(e["gap"] for e in failures), [21]*4 + [22])
            self.assertEqual(sum(e["action"] == "ack" for e in failures), 1)
        self.assertEqual({(m["profile"], m["pipeline"]) for m in report["model"]},
                         {(p, t) for p in ("next_tail", "next_tail-silent") for t in (True, False)})
        for m in report["model"]:
            self.assertEqual((m["domain"], m["reset"], m["controllers"], m["records"]),
                             ("I_boot", "warm", "none", 121))
            self.assertTrue(0 < m["steps"] <= m["max_steps"] == 50_000_000)
