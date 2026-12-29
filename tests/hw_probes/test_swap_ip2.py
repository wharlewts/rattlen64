"""Machine words, swaped treatments and freeze boundaries for next_swap."""
from collections import Counter
import struct
import unittest

import check_swap as checker
import check_repeat
import swap_ip2 as probe
from run import decode
from test_evidence import digest
from test_ip2_predictions import fixture


class SwapTests(unittest.TestCase):
    def test_linked_words(self):
        dis = "80000690 <probe_swap>:\n800018e8 <probe_swap_end>:\n"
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
        _, rows = decode("next_swap", 42, fixture(probe))
        self.assertEqual([r[5] for r in rows], list(probe.EXPECTED.values()))
        self.assertEqual(len(rows), 121)
        for seq in range(121):
            with self.subTest(seq=seq), self.assertRaises(ValueError):
                decode("next_swap", 42, fixture(probe, seq))

    def test_addresses_per_cycle(self):
        kernel = checker.KERNEL
        self.assertEqual(kernel[0x570:], check_repeat.KERNEL[0x570:])
        words = struct.unpack(f">{len(kernel)//4}I", kernel)
        self.assertEqual(words.count(0x0C000300), 40)
        self.assertEqual(words[13], 0x34110003)
        self.assertEqual(words[254:257], (0x2631FFFF, 0x16200020, 0))
        self.assertEqual(words[288:294], (0x3A290002, 0x2D290001, 0x00094880,
                                          0x00A99023, 0x1000FEE9, 0x00A99821))
        for n in range(120):
            gap, action = probe.trial(2540 + n // 10, n % 10)
            imm = words[19 + 6 * (n % 40)]
            delta = 4 if 40 <= n < 80 else 0
            offset = {5: 0, 18: -delta, 19: delta}[(imm >> 21) & 31]
            target = 0x80001740 + offset + (imm & 0xffff)
            self.assertEqual(0x8000188c - target, 4 * (gap - 2))
            if action < 2 or gap in (16, 24):
                self.assertEqual((imm >> 21) & 31, 5)

    def test_pass_structure(self):
        data = list(probe.rows(probe.EXPECTED))
        self.assertEqual(Counter(r["split"] for r in data),
                         {"control": 24, "train": 32, "swap": 32, "restore": 32})
        for i in range(40):
            a, b, c = data[i], data[i+40], data[i+80]
            self.assertEqual(a["gap"], c["gap"])
            self.assertEqual(a["action"], c["action"])
            self.assertEqual(a["action"], b["action"])
            if a["split"] == "control":
                self.assertEqual(a["gap"], b["gap"])
                continue
            self.assertEqual(a["gap"] + b["gap"], 37)
            self.assertEqual(b["partner"] // 5, (i % 10) // 5)
            partner = data[i // 10 * 10 + b["partner"]]
            self.assertEqual(b["target"], partner["target"])
            self.assertEqual(c["partner"], i % 10)

    def test_drift_preserves_discrimination(self):
        words = probe.EXPECTED.copy()
        self.assertEqual(probe.score(words)["separating"], 0)
        words[2540, 0] ^= probe.IP2
        frozen = [(r["by_gap"], r["by_slot"]) for r in probe.rows(words)]
        words[2544, 3] ^= probe.IP2
        words[2544, 1] ^= probe.IP2
        self.assertEqual(frozen, [(r["by_gap"], r["by_slot"]) for r in probe.rows(words)])
        score = probe.score(words)
        self.assertEqual(score["swapped_outcomes"], {"gap": 2, "both": 29, "neither": 1})
        self.assertEqual(score["by_restoration"]["stable"]["gap"], 1)
        self.assertEqual(score["by_restoration"]["drift"]["gap"], 1)
        self.assertEqual(score["swap"]["errors"]["by_slot"], 3)
        self.assertEqual(score["swap"]["errors"]["by_gap"], 1)
        words[2544, 0] ^= probe.IP2
        self.assertEqual(probe.score(words)["swapped_outcomes"]["slot"], 1)

    def test_invalid_context(self):
        words = probe.EXPECTED.copy()
        words[2540, 0] ^= 1
        words[2544, 4] ^= 2
        score = probe.score(words)
        self.assertEqual(score["swap"]["invalid"]["by_slot"], 1)
        self.assertEqual(score["swap"]["invalid"]["by_gap"], 1)
        self.assertEqual(score["swapped_outcomes"], {"missing_source": 2, "bad_context": 1, "both": 29})
        self.assertEqual(score["context_failures"], [[2540, 0], [2544, 4]])
        with self.assertRaises(ValueError):
            probe.trained(words, (2544, 0))
        words[2552, 0] ^= 1
        with self.assertRaises(ValueError):
            probe.score(words)
        del words[2540, 2]
        with self.assertRaises(ValueError):
            probe.score(words)

    def test_campaign_order(self):
        words = probe.EXPECTED.copy()
        key = digest(words)
        words[2551, 0] ^= 0x400
        changed = digest(words)
        before = probe.EXPECTED[2551, 0]
        runs = [dict(silent=i % 2 == 0, digest=changed if i == 4 else key) for i in range(6)]
        report = dict(domain="I_boot", reset="warm", memory_bytes=8 << 20,
                      blocks={"panel": dict(group="next_swap", runs=runs)},
                      outputs={key: [], changed: [[2551, 0, before, words[2551, 0]]]})
        scores = list(probe.report(report))
        self.assertEqual([r["restore"]["errors"]["frozen"] for r in scores], [0, 0, 0, 0, 1, 0])
        self.assertEqual(len(list(probe.report(report, full=True))), 720)
        runs[0]["silent"] = False
        with self.assertRaises(ValueError):
            list(probe.report(report))
        report["reset"] = "cold"
        with self.assertRaises(ValueError):
            list(probe.report(report))
