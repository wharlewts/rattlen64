import unittest

from check_masks import SEEDS, inventory, validate


def report(mask):
    tracks = {}
    for key, counts in inventory().items():
        n = sum(counts.values())
        opcodes = {op: dict(tested=v, passed=v, mismatches=0) for op, v in counts.items()}
        tracks[key] = dict(track=key, vectors_tested=n, passed=n, mismatches=0,
                           per_opcode=opcodes, minimal_reproducers={})
    return dict(seed_xor=mask, seeds={k: v ^ mask for k, v in SEEDS.items()},
                tracks=tracks, rsp_per_op=3000, total_vectors_tested=575529,
                total_passed=575529, total_mismatches=0)


class TestMasks(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(validate(map(report, reversed(range(64)))), 36833856)

    def test_partial_or_repeated(self):
        with self.assertRaisesRegex(ValueError, "missing masks"):
            validate([report(0)])
        with self.assertRaisesRegex(ValueError, "duplicate mask"):
            validate([report(0), report(0)])

    def test_invalid_data_even_with_passing_total(self):
        r = report(1)
        r["seeds"]["rsp_vu"] ^= 1
        with self.assertRaisesRegex(ValueError, "wrong seeds"):
            validate([r])
        r = report(1)
        del r["tracks"]["cop1_fpu"]
        with self.assertRaisesRegex(ValueError, "configuration"):
            validate([r])
        r = report(1)
        op = next(iter(r["tracks"]["vr4300_cpu"]["per_opcode"].values()))
        op["passed"] -= 1
        with self.assertRaisesRegex(ValueError, "passed"):
            validate([r])
