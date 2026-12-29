"""No held-out measurements. Build synthetic resets from first-visit predictions."""
from copy import deepcopy
import unittest

import phase_holdout as hold


def fixture():
    replay = hold.read(hold.TRAIN / "rp-first.json")
    template = replay["runs"]
    replay["runs"] = []
    campaign = dict(domain="I_boot", reset="warm", memory_bytes=8 << 20, unique_nonces=24,
                    blocks={}, outputs={})
    for name in hold.PANELS:
        group = "next_" + name
        label = "h3:" + name
        rows = [r for r in template if r["block"] == "h1:" + name]
        images = list(dict.fromkeys(r["image"] for r in rows))
        samples = []
        for i, row in enumerate(rows):
            candidates = [hold.predicted(replay, group, key) for key in row["predictions"]]
            # Make phase 3 perfect on three panels. Never let that change phase 0.
            actual = candidates[1].copy()
            if name == "sled":
                actual = candidates[0].copy()
                actual[1840, 0] ^= 1
                if i % 2 == 0:
                    actual[1851, 0] ^= 1
            key = hold.digest(b"".join(w.to_bytes(4, "big") for w in actual.values()))
            base = hold.model(group)
            changes = [[*k, base[k], v] for k, v in actual.items() if base[k] != v]
            campaign["outputs"][key] = changes
            misses = [{k for k, v in c.items() if v != actual[k]} for c in candidates]
            errors = list(map(len, misses))
            row.update(block=label, digest=key, immediate=len(changes), errors=errors,
                       best_fixed=min(errors), outside_union=len(set.intersection(*misses)))
            replay["runs"].append(row)
            samples.append(dict(silent=images.index(row["image"]) == 1, digest=key,
                                unresolved=len(changes)))
        campaign["blocks"][label] = dict(group=group, runs=samples, rom_sha256=images)
    return replay, campaign


class HoldoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = hold.training()
        cls.data = fixture()

    def setUp(self):
        self.replay, self.campaign = deepcopy(self.data)

    def score(self):
        return hold.score(self.replay, self.campaign, self.frozen)

    def test_selection(self):
        self.assertEqual((self.frozen["phase"], self.frozen["totals"], self.frozen["words"]),
                         (0, [232, 254, 290], 5088))
        self.assertEqual(hold.choose([2, 2, 2]), 0)
        self.assertEqual(hold.choose([3, 2, 2]), 3)
        self.assertEqual(hold.choose([3, 3, 1]), 6)

    def test_global_phase_only(self):
        result = self.score()
        self.assertEqual((result["phase"], result["resets"], result["words"]), (0, 24, 2544))
        self.assertEqual(result["errors"], sum(r["errors"][0] for r in self.replay["runs"]))
        self.assertGreater(result["errors"], sum(r["best_fixed"] for r in self.replay["runs"]))
        self.assertEqual(result["unresolved"], result["errors"])
        sled = result["panels"]["sled"]
        self.assertEqual((sled["words"], sled["errors"]), (726, 9))
        self.assertEqual((sled["reserved_words"], sled["reserved_errors"]), (144, 3))
        self.assertEqual([r["reserved_errors"] for r in sled["resets"]], [1, 0, 1, 0, 1, 0])

    def test_exclude_noncore(self):
        before = self.score()
        for name in ("h1:post", "h2:phase", "h3:repeat", "side:margin", "t1:tail"):
            self.replay["runs"].append(dict(block=name))
            self.campaign["blocks"][name] = dict(runs=[{}])
            self.campaign["unique_nonces"] += 1
        self.assertEqual(before, self.score())

    def test_reject_wrong_runners(self):
        self.replay["runners"].reverse()
        with self.assertRaisesRegex(ValueError, "runner"):
            self.score()

    def test_reject_wrong_error_counts(self):
        self.replay["runs"][0]["errors"][0] += 1
        with self.assertRaisesRegex(ValueError, "error count"):
            self.score()

    def test_reject_changed_words(self):
        key = self.replay["runs"][0]["predictions"][0]
        self.replay["predictions"][key].append([0, 0, 0, 1])
        with self.assertRaisesRegex(ValueError, "prediction digest"):
            self.score()
        self.replay = deepcopy(self.data[0])
        key = self.replay["runs"][0]["digest"]
        self.campaign["outputs"][key][0][3] ^= 1
        with self.assertRaises(ValueError):
            self.score()

    def test_reject_unpaired_or_missing_runs(self):
        for field in ("image", "digest", "block"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.replay = deepcopy(self.data[0])
                self.replay["runs"][0][field] = "changed"
                self.score()

    def test_reject_wrong_context(self):
        for field, bad in (("domain", "other"), ("memory_bytes", 4194304),
                           ("reset", "cold"), ("unique_nonces", 23)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.campaign = deepcopy(self.data[1])
                self.campaign[field] = bad
                self.score()


if __name__ == "__main__":
    unittest.main()
