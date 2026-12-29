"""Independent static geometry, crossover and scoped registration checks."""
import struct
import unittest

import align_ip2 as study
from check_align import Checker
import repeat_ip2 as original
from test_evidence import digest


def fixture():
    result = dict(domain="I_boot", reset="warm", memory_bytes=8 << 20,
                  unique_nonces=18, blocks={}, outputs={})
    for pad, group in enumerate(study.GROUPS):
        words = study.expected(pad)
        key = digest(words)
        result["outputs"][key] = []
        runs = [dict(silent=bool(i % 2), digest=key) for i in range(6)]
        result["blocks"][group] = dict(group=group, runs=runs, capture_commit="a" * 40,
                                       capture_diff="0" * 64)
    return result


class AlignmentTests(unittest.TestCase):
    def test_static_kernel(self):
        dis = "80000690 <probe_align>:\n800018e8 <probe_align_end>:\n"
        for pad in range(3):
            checker = Checker(pad)
            image = bytearray(0x1290) + checker.KERNEL
            self.assertEqual(checker.check_image(dis, image), 0x80000690)
            with self.assertRaises(ValueError):
                Checker((pad+1) % 3).check_image(dis, image)
            for offset in range(0x1290, len(image), 4):
                image[offset] ^= 1
                with self.subTest(pad=pad, offset=offset), self.assertRaises(ValueError):
                    checker.check_image(dis, image)
                image[offset] ^= 1

    def test_geometry(self):
        for pad in range(3):
            kernel = Checker(pad).KERNEL
            words = struct.unpack(f">{len(kernel)//4}I", kernel)
            store = (0x80001788 - 0x80000690) // 4
            early = (0x8000188c - 0x80000690) // 4
            self.assertEqual(words[store], 0xac6e0000)
            self.assertEqual(words[early], 0x40186800)
            self.assertEqual(words[store+1:early], (0,) * pad + (0x02000008,) + (0,) * (63-pad))
            for i in range(40):
                gap, _ = original.trial(2500 + i // 10, i % 10)
                target = 0x80001740 + (words[19 + i * 6] & 0xffff)
                self.assertEqual(pad + 2 + (0x8000188c - target)//4, gap)
                if gap in (18, 19):
                    self.assertEqual(target & ~31, 0x80001840)

    def test_registration(self):
        platform, predictions = study.run.PLATFORM, study.run.EXPECTED.copy()
        with study.registered():
            for pad, group in enumerate(study.GROUPS):
                rows = study.physical.cases(group, True)
                self.assertEqual(len(rows), 121)
                self.assertEqual(study.campaign.model(group), study.expected(pad))
                with self.assertRaises(ValueError):
                    study.physical.cases(group)
            with self.assertRaises(ValueError), study.registered():
                pass
        self.assertEqual(study.run.PLATFORM, platform)
        self.assertEqual(study.run.EXPECTED, predictions)

    def test_comparison(self):
        earlier = {k: v for k, v in original.EXPECTED.items() if k[0] < 2512}
        newer = earlier.copy()
        earlier[2500, 0] ^= original.IP2
        result = study.comparison(earlier, newer, 2)
        self.assertEqual(result["locations"]["gap_only"], [[2680, 3]])
        self.assertEqual(result["locations"]["gap18_changes"], [[2680, 0]])
        self.assertEqual(result["counts"]["both"], 47)
        newer[2500, 3] ^= original.IP2
        self.assertEqual(study.comparison(earlier, newer, 2)["counts"]["target_only"], 1)
        earlier[2500, 0] ^= 1
        result = study.comparison(earlier, newer, 2)
        self.assertEqual(result["locations"]["invalid_target"], [[2680, 3]])
        self.assertEqual(result["locations"]["by_gap"], [[2680, 3]])
        newer[2500, 3] ^= 1
        self.assertEqual(study.comparison(earlier, newer, 2)["counts"]["context_failures"], 1)

    def test_capture_identity_and_digest(self):
        with study.registered():
            report = fixture()
            rows = study.score(report, range(3))
            self.assertEqual(len(rows), 18)
            self.assertEqual([r["ordinal"] for r in rows[:6]], [1, 1, 2, 2, 3, 3])
            self.assertEqual([r["comparison"]["counts"]["both"] for r in rows[6:]], [48]*12)
            for key, wrong in (("unique_nonces", 17), ("reset", "cold")):
                with self.assertRaises(ValueError):
                    study.score(report | {key: wrong}, range(3))
            group = report["blocks"]["next_align1"]
            group["capture_diff"] = "b" * 64
            with self.assertRaises(ValueError):
                study.score(report, range(3))
            group["capture_diff"] = "0" * 64
            report["outputs"][group["runs"][0]["digest"]] = [[2660, 0, 0x01010202, 1]]
            with self.assertRaises(ValueError):
                study.score(report, range(3))
