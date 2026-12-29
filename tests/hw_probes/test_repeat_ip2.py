"""Machine words, repeated treatments and freeze boundaries for next_repeat."""
from collections import Counter
import struct
import unittest

import check_repeat as checker
import check_sled
import repeat_ip2 as probe
from run import decode
from test_evidence import digest
from test_ip2_predictions import fixture


class RepeatTests(unittest.TestCase):
    def test_linked_words(self):
        dis = "80000690 <probe_repeat>:\n800018e8 <probe_repeat_end>:\n"
        image = bytearray(0x1290) + checker.KERNEL
        self.assertEqual(checker.check_image(dis, image), 0x80000690)
        for bad in ("", dis * 2, dis.replace("0690", "06a0")):
            with self.assertRaises(ValueError):
                checker.check_image(bad, image)
        for offset in range(0x1290, len(image), 4):
            image[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                checker.check_image(dis, image)
            image[offset] ^= 1

    def test_all_measurements(self):
        _, rows = decode("next_repeat", 42, fixture(probe))
        self.assertEqual([r[5] for r in rows], list(probe.EXPECTED.values()))
        self.assertEqual(len(rows), 121)
        for seq in range(121):
            with self.subTest(seq=seq), self.assertRaises(ValueError):
                decode("next_repeat", 42, fixture(probe, seq))

    def test_sled_identity_and_loop(self):
        kernel = checker.KERNEL
        self.assertEqual(kernel[0x10b0:], check_sled.KERNEL[0x10b0:])
        words = struct.unpack(f">{len(kernel)//4}I", kernel)
        self.assertEqual(words.count(0x0C000300), 40)
        self.assertEqual(words[13], 0x34110003)  # three schedule cycles
        self.assertEqual(words[254:257], (0x2631FFFF, 0x1620FF0E, 0))
        self.assertEqual([v & 0xffff for v in words if v >> 16 == 0xBCB4], list(range(0, 448, 32)))
        for n in range(120):
            cid, col = 2500 + n // 10, n % 10
            gap, _ = probe.trial(cid, col)
            store, early = probe.pcs(cid, col)
            self.assertEqual((store, early), (0x80001788, 0x8000188C))
            target = 0x80001740 + (words[19+6*(n % 40)] & 0xffff)
            self.assertGreaterEqual(target, store+12)
            self.assertEqual(early - target, 4 * (gap - 2))

    def test_balanced_schedule(self):
        data = list(probe.rows(probe.EXPECTED))
        groups = Counter(r["split"] for r in data)
        self.assertEqual(groups, {"control": 24, "train": 32, "held": 64})
        for cycle in range(3):
            subset = data[40*cycle:40*cycle+40]
            for col in (0, 1, 3, 4, 5, 6, 8, 9):
                self.assertEqual(sorted(r["target"] for r in subset[col::10]), list("ABCD"))
            controls = [(r["gap"], r["action"]) for r in subset if r["split"] == "control"]
            self.assertEqual(controls, [(16, "ack"), (24, "assert"), (18, "disable"), (19, "enable"),
                                        (16, "assert"), (24, "ack"), (18, "enable"), (19, "disable")])
        for tag, gap, action in (("A", 18, "ack"), ("B", 18, "assert"),
                                 ("C", 19, "ack"), ("D", 19, "assert")):
            selected = [r for r in data if r["target"] == tag]
            self.assertEqual([(r["gap"], r["action"]) for r in selected], [(gap, action)] * 24)
            self.assertEqual(len([r for r in selected if r["split"] == "held"]), 16)

    def test_no_leak_or_vote(self):
        words = probe.EXPECTED.copy()
        words[2500, 0] ^= probe.IP2
        base = probe.score(words)
        self.assertEqual(base["held"]["errors"],
                         dict(model=0, frozen=0, later=32, first=16, schedule=2))
        self.assertEqual(base["control"]["errors"]["frozen"], 6)
        self.assertEqual(base["within_reset"]["A"]["flips"], 1)
        self.assertTrue(base["within_reset"]["A"]["varies"])
        old = list(probe.rows(words))
        words[2504, 0] ^= probe.IP2
        words[2505, 4] ^= probe.IP2  # isolated gap-19 discrepancy
        new = list(probe.rows(words))
        for before, after in zip(old, new, strict=True):
            for name in probe.RULES:
                self.assertEqual(before[name], after[name])
        self.assertEqual(probe.score(words)["within_reset"]["C"]["flips"], 2)
        with self.assertRaises(ValueError):
            probe.trained(words, (2504, 0))

    def test_bad_context_invalidates_only_dependent_predictions(self):
        words = probe.EXPECTED.copy()
        words[2500, 0] ^= 1
        result = probe.score(words)
        self.assertEqual(result["held"]["invalid"],
                         dict(model=0, frozen=0, later=0, first=16, schedule=2))
        self.assertEqual(result["context_failures"], [[2500, 0]])
        self.assertEqual(result["within_reset"]["A"]["bits"], "?" + "0" * 23)
        self.assertFalse(result["within_reset"]["A"]["varies"])
        words[2512, 0] ^= 1
        with self.assertRaises(ValueError):
            probe.score(words)
        del words[2500, 1]
        with self.assertRaises(ValueError):
            probe.score(words)

    def test_campaign_order(self):
        words = probe.EXPECTED.copy()
        key = digest(words)
        words[2511, 0] ^= 0x400
        changed = digest(words)
        before = probe.EXPECTED[2511, 0]
        runs = [dict(silent=i % 2 == 0, digest=changed if i == 4 else key) for i in range(6)]
        report = dict(domain="I_boot", reset="warm", memory_bytes=8 << 20,
                      blocks={"panel": dict(group="next_repeat", runs=runs)},
                      outputs={key: [], changed: [[2511, 0, before, words[2511, 0]]]})
        scores = list(probe.report(report))
        self.assertEqual([r["held"]["errors"]["frozen"] for r in scores], [0, 0, 0, 0, 1, 0])
        self.assertEqual(len(list(probe.report(report, full=True))), 720)
        runs[0]["silent"] = False
        with self.assertRaises(ValueError):
            list(probe.report(report))
        report["reset"] = "cold"
        with self.assertRaises(ValueError):
            list(probe.report(report))
