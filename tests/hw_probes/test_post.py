"""Resident panels, transition gates and held-gap predictions."""
import struct
import unittest

import check_edges
import check_post
import check_sled
import edges
import post
import post_study as study
from run import decode
import sled
from test_ip2_predictions import fixture

PAIRS = ((post, check_post), (sled, check_sled))


def sample(profile, mi=12, sp=20):
    result = profile.EXPECTED.copy()
    for n, gap in enumerate(profile.GAPS):
        for i in range(4):
            if gap < (mi if i < 2 else sp):
                result[profile.GROUP[1] + n, i] ^= 0x400
    return result


class ResidentTests(unittest.TestCase):
    def test_machine_words(self):
        for p, checker in PAIRS:
            symbol = "probe_" + p.__name__
            dis = f"80000690 <{symbol}>:\n{checker.END:08x} <{symbol}_end>:\n"
            image = bytearray(0x1290) + checker.KERNEL
            self.assertEqual(checker.check_image(dis, image), 0x80000690)
            for offset in range(0x1290, len(image), 4):
                image[offset] ^= 1
                with self.subTest(symbol=symbol, offset=offset), self.assertRaises(ValueError):
                    checker.check_image(dis, image)
                image[offset] ^= 1
            for bad in ("", dis * 2, dis.replace("0690", "06a0")):
                with self.assertRaises(ValueError):
                    checker.check_image(bad, image)

    def test_every_record(self):
        for p, _ in PAIRS:
            group = "next_" + p.__name__
            _, rows = decode(group, 42, fixture(p))
            self.assertEqual([r[5] for r in rows], list(p.EXPECTED.values()))
            for seq in range(len(rows)):
                with self.subTest(group=group, seq=seq), self.assertRaises(ValueError):
                    decode(group, 42, fixture(p, seq))

    def test_all_targets(self):
        for p, checker in PAIRS:
            words = struct.unpack(f">{len(checker.KERNEL)//4}I", checker.KERNEL)
            targets = [w & 0xFFFF for w in words if w >> 16 == 0x24B0]
            addresses = [0x80000000 | (w & 0xFFFF) for w in words if w >> 16 == 0x34A5]
            fills = [w & 0xFFFF for w in words if w >> 16 == 0xBCB4]
            self.assertEqual(fills, list(range(0, 448, 32)))
            self.assertEqual(words.count(0x00A0F809), 4)
            for n, (gap, start, offset) in enumerate(zip(p.GAPS, addresses, targets, strict=True)):
                cid = p.GROUP[1] + n
                sw, early = p.pcs(cid, 0)
                for i in range(4):
                    self.assertEqual(p.pcs(cid, i), (sw, early))
                self.assertEqual(start + 72, sw)
                first, last = (sw - checker.BASE) // 4, (early - checker.BASE) // 4
                self.assertEqual(words[first], 0xAC6E0000)
                self.assertEqual(words[last], 0x40186800)
                if p is sled:
                    self.assertEqual((sw, early), (0x80001788, 0x8000188C))
                    self.assertEqual(words[first+1:first+3], (0x02000008, 0))
                    self.assertEqual(start + offset, sled.target(cid))
                    self.assertGreaterEqual(start + offset, sw + 12)
                    self.assertEqual((early - start - offset) // 4 + 2, gap)
                    self.assertEqual(words[first+3:last], (0,) * 62)
                else:
                    self.assertEqual(words[first+1:last], (0,) * gap)

    def test_original_addresses(self):
        for n, gap in enumerate(edges.GAPS):
            old = edges.pcs(1410+n, 0)
            self.assertEqual(post.pcs(1800+post.GAPS.index(gap), 0), old)
            start = post.STARTS[gap] - check_post.BASE
            end = start + 4 * len(check_edges.trial(gap, 8))
            self.assertEqual(check_post.KERNEL[start:end], check_edges.KERNEL[start:end])

    def test_calibration_and_holdouts(self):
        data = [sample(post, 11, 19) for _ in range(6)]
        thresholds = study.calibrate(data)
        self.assertEqual(thresholds["mi"], dict(calibrated=True, gap=11, interval=[11, 11]))
        self.assertEqual(thresholds["sp"], dict(calibrated=True, gap=20, interval=[19, 20]))
        self.assertEqual(tuple(g for g in sled.GAPS if g not in post.GAPS), sled.HELD)
        rows = list(study.rows("next_sled", sample(sled, 11, 19), thresholds))
        held = [r for r in rows if r["held"]]
        self.assertEqual(len(held), 24)
        self.assertEqual(study.score(held)["conditional_errors"], 2)
        self.assertEqual(study.score([r for r in rows if not r["held"]])["conditional_errors"], 0)
        nominal = list(study.rows("next_post", sample(post), thresholds))
        self.assertEqual(study.score(nominal)["fixed_errors"], 0)
        self.assertEqual(study.score(nominal)["sp_range_errors"], 0)
        for threshold in (16, 25):
            errors = list(study.rows("next_post", sample(post, 12, threshold), thresholds))
            self.assertEqual(study.score(errors)["sp_range_errors"], 2)

    def test_no_voting_or_reordering(self):
        for mask in (1, 0x400):
            data = [sample(post, 12, 22) for _ in range(6)]
            data[-1][1816, 2] ^= mask
            thresholds = study.calibrate(data)
            self.assertTrue(thresholds["mi"]["calibrated"])
            self.assertFalse(thresholds["sp"]["calibrated"])
            self.assertEqual(thresholds["sp"]["gap"], 20)
        for run in data:
            for i in (0, 1):
                run[1814, i] ^= 0x400
        self.assertFalse(study.calibrate(data)["mi"]["calibrated"])
        with self.assertRaises(ValueError):
            study.calibrate(data[:5])
        data[0][1830, 0] ^= 1
        with self.assertRaises(ValueError):
            study.calibrate(data)

    def test_inventory(self):
        from test_evidence import digest
        data = dict(domain="I_boot", reset="warm", memory_bytes=8 << 20, outputs={}, blocks={})
        for p in post, sled:
            words = sample(p)
            key = digest(words)
            data["outputs"][key] = [[c, i, word, words[c, i]] for (c, i), word in p.EXPECTED.items()
                                    if words[c, i] != word]
            runs = [dict(silent=i >= 3, digest=key) for i in range(6)]
            data["blocks"][p.__name__] = dict(group="next_" + p.__name__, capture_commit="demo",
                                              capture_diff="demo", rom_sha256=["a", "b"], runs=runs)
        frozen = study.freeze(data)
        self.assertEqual(len(frozen["holdout"]), 24)
        scores = list(study.report(data, frozen))
        self.assertEqual(len(scores), 18)
        self.assertFalse(any(s["conditional_errors"] for s in scores))
        self.assertEqual(len(list(study.report(data, frozen, True))), 1440)
        data["blocks"]["post"]["runs"][3]["silent"] = False
        with self.assertRaises(ValueError):
            study.freeze(data)
