"""Synthetic checks for the pre-registered zero end-line exception."""
from copy import deepcopy
import unittest

from test_vidark import sample
from test_vidark_evidence import exhaustive_scores
from vidark import DARK, contrast, decode_words
from vidark_zero import IMAGES, analyze


def packet(delta):
    words = sample(active=delta)
    for case in (2522, 2524, 2525, 2527, 2530, 2532, 2533, 2535):
        words[10 + 7*(case-2521)] &= ~1023
    return words


def audit(raw):
    samples = [decode_words(words, "hardware") for words in raw]
    varying = [dict(id=cid, index=i, values=list(v)) for (cid, i), v in
               zip(DARK.keys, zip(*raw, strict=True), strict=True) if len(set(v)) > 1]
    return dict(group="next_vidark", reset="warm", domain="I_boot", memory_bytes=8 << 20,
                controllers="none", capture_commit="a"*40, capture_diff="b"*64,
                frames=["720x480"] * 6, rom_sha256=IMAGES.copy(), samples=samples, varying=varying,
                normal=contrast(samples[:3]), silent=contrast(samples[3:]))


class ZeroLineTests(unittest.TestCase):
    def test_separate_scores(self):
        for delta, prediction in ((3200, "conditional prediction supported"), (300, "unresolved")):
            lab = audit([packet(delta+i*10) for i in range(6)])
            original = deepcopy(lab)
            result = analyze(lab)
            self.assertEqual(lab, original)
            self.assertTrue(result["eligible"])
            self.assertEqual(result["outcome"], prediction)
            self.assertEqual(result["strict_unresolved_controls"], [8] * 6)
            for key, trio in (("normal", lab["samples"][:3]), ("silent", lab["samples"][3:])):
                self.assertEqual(result[key], exhaustive_scores(trio))
                self.assertEqual(lab[key][0]["active"]["verdict"], "invalid controls")

    def test_all_or_nothing(self):
        # Same strict error label can conceal a wrong origin, a missing
        # start or a different invalid end. Require all three independently.
        mutations = [(0, 1), (5, 32), (120, 1), (123, 32), (10, 110)]
        for case in (2522, 2524, 2525, 2527, 2530, 2532, 2533, 2535):
            base = 8 + 7*(case-2521)
            mutations += [(base+i, v) for i,v in
                          ((0, 1<<20), (1, 2), (1, 2<<10), (2, 2), (2, 110),
                           (2, 2<<10), (2, 2<<20), (3, 1<<23), (4, 4096),
                           (5, 1), (6, 1), (8, 2))]
        mutations += [(19, 1), (24, 168 ^ 110)]  # hot tally and active duration
        for pos, flip in mutations:
            raw = [packet(3200) for _ in range(6)]
            raw[5][pos] ^= flip
            result = analyze(audit(raw))
            with self.subTest(pos=pos, flip=flip):
                self.assertFalse(result["eligible"])
                self.assertTrue(result["failures"][5])
                self.assertEqual(result["outcome"], "inconclusive")
                self.assertEqual((result["normal"], result["silent"]), ([], []))

    def test_tampering(self):
        for keys in (("reset",), ("rom_sha256", 0), ("frames", 2), ("samples", 0, "failures"),
                     ("samples", 1, "digest"), ("varying",), ("normal", 0, "blank", "verdict")):
            lab = audit([packet(3200) for _ in range(6)])
            target = lab
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = "changed"
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                analyze(lab)


if __name__ == "__main__":
    unittest.main()
