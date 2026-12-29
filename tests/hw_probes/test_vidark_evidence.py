"""Rebuild the reduced VI mode study without a ROM, a runner or a console."""
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import struct
import unittest

from vidark import DARK, contrast, decode_words
from vidark_zero import analyze


ARCHIVE = Path(__file__).resolve().parents[2] / "docs/validation/hourly-vi.json"
SCOPE = dict(domain="I_boot", reset="warm", memory_bytes=8388608, controllers="none")
NAMES = ("next_vidark", "next_vidark-silent")
IMAGES = ["d5566171aeaf7a1d78aa6082a787c485018e50e70aa817d17fb3cd47f0015b6c",
          "10b28708aa589f7e980fbaadb1003b1588e764a1867d5300802a504301e4c380"]
RUNNER = "f7c8871ec5a70def198becfc4a71c54bbd30cbae1538131e23c81654dbdc65de"
# Independent conflict cells in the order of the table in vidark.md.
CELLS = {2: [2523, 2526, 2524, 2525], 3: [2534, 2531, 2533, 2532]}


def exhaustive_scores(samples):
    """Enumerate all 3^4 assignments, without the adapter's signed extrema shortcut."""
    def values(sa, oa, sb, ob):
        return dict(active=sa-oa, blank=sb-ob, interaction=(sa-oa)-(sb-ob),
                    same_active_minus_blank=sa-sb, other_active_minus_blank=oa-ob)

    result = []
    for cpu, cases in CELLS.items():
        columns = [[s["visits"][cid-2521][3] for s in samples] for cid in cases]
        pairs = [values(*v) for v in zip(*columns, strict=True)]
        all_passes = [values(*v) for v in product(*columns)]
        row = dict(cpu_bank=cpu, cases=cases)
        for key in pairs[0]:
            totals = [p[key] for p in all_passes]
            low, high = min(totals), max(totals)
            if low > 1024:
                verdict = "positive"
            elif high < -1024:
                verdict = "negative"
            elif max(map(abs, totals)) <= 1024:
                verdict = "inside band"
            else:
                verdict = "unresolved"
            row[key] = dict(paired=[p[key] for p in pairs], bounds=[low, high], verdict=verdict)
        result.append(row)
    return result


class VIDarkEvidence(unittest.TestCase):
    def check_sample(self, row, mode):
        self.assertEqual(len(row["header"]), 8)
        self.assertEqual(len(row["visits"]), 16)
        self.assertTrue(all(len(visit) == 7 for visit in row["visits"]))
        self.assertEqual(len(row["restore"]), 4)
        words = row["header"] + sum(row["visits"], []) + row["restore"]
        self.assertTrue(all(type(w) is int and 0 <= w <= 0xffffffff for w in words))
        self.assertEqual(row["digest"], sha256(struct.pack(">124I", *words)).hexdigest())
        rebuilt = decode_words(words, mode)
        self.assertEqual(rebuilt["failures"], [])
        self.assertIs(type(row["unresolved_controls"]), int)
        self.assertEqual(rebuilt["unresolved_controls"], 0)
        if mode != "hardware":
            self.assertIs(type(row["steps"]), int)
            self.assertTrue(0 < row["steps"] <= 50_000_000)
            rebuilt["steps"] = row["steps"]
        self.assertEqual(rebuilt, row)
        return words

    def check_trio(self, samples, scores, mode):
        self.assertEqual(len(samples), 3)
        words = [self.check_sample(s, mode) for s in samples]
        if mode == "default":
            self.assertEqual(scores, [])
        else:
            self.assertEqual(scores, exhaustive_scores(samples))
            self.assertEqual(scores, contrast(samples))
        return words

    def check_model(self, model):
        self.assertEqual(model["unique_nonces"], 12)
        self.assertEqual(set(model["profiles"]), {"default", "pipeline"})
        for mode, profiles in model["profiles"].items():
            self.assertEqual(set(profiles), set(NAMES))
            for name, image in zip(NAMES, IMAGES, strict=True):
                row = profiles[name]
                self.assertIs(row["discovery"], True)
                for key, value in dict(**SCOPE, mode=mode, profile=name, rom_sha256=image,
                                       max_steps=50_000_000, runner_sha256=RUNNER).items():
                    self.assertEqual(row[key], value, key)
                self.check_trio(row["samples"], row["contrasts"], mode)
                self.assertEqual(len({s["digest"] for s in row["samples"]}), 1)
                for score in row["contrasts"]:
                    for key in ("active", "blank", "interaction", "same_active_minus_blank",
                                "other_active_minus_blank"):
                        self.assertEqual(score[key]["verdict"], "inside band")

    def check_identity(self, lab):
        self.assertEqual(lab["group"], "next_vidark")
        self.assertEqual(lab["rom_sha256"], IMAGES)
        for key, value in SCOPE.items():
            self.assertEqual(lab[key], value, key)
        self.assertRegex(lab["capture_commit"], r"^[0-9a-f]{40}\Z")
        self.assertRegex(lab["capture_diff"], r"^[0-9a-f]{64}\Z")
        self.assertEqual(len(lab["frames"]), 6)
        for frame in lab["frames"]:
            self.assertIn(frame, ("720x240", "720x480"))
        self.assertEqual(len(lab["samples"]), 6)

    def check_rejected(self, lab):
        self.check_identity(lab)
        # The guard exits before buffer verification or the first mode change.
        # All sixteen visit records retain the untouched initialization word.
        sentinel = 0xdeadbeef
        words = [1, 0x20e, 0x100000, 320, sentinel, 0x20, 525, 0xc15]
        words += [sentinel] * (16 * 7) + [0, 0, 0, 0x20]
        expected = decode_words(words, "hardware")
        self.assertEqual(expected["digest"], sha256(struct.pack(">124I", *words)).hexdigest())
        self.assertEqual(expected["unresolved_controls"], 66)
        self.assertEqual(lab["samples"], [expected] * 6)
        self.assertEqual(lab["varying"], [])
        # Zero differences between sentinels convey no timing information.
        invalid = contrast([expected] * 3)
        for score in invalid:
            for key in ("active", "blank", "interaction", "same_active_minus_blank",
                        "other_active_minus_blank"):
                self.assertEqual(score[key]["verdict"], "invalid controls")
        self.assertEqual(lab["normal"], invalid)
        self.assertEqual(lab["silent"], invalid)

    def check_hardware(self, lab):
        self.check_identity(lab)
        words = self.check_trio(lab["samples"][:3], lab["normal"], "hardware")
        words += self.check_trio(lab["samples"][3:], lab["silent"], "hardware")
        varying = [dict(id=cid, index=i, values=list(v)) for (cid, i), v in
                   zip(DARK.keys, zip(*words, strict=True), strict=True) if len(set(v)) > 1]
        self.assertEqual(lab["varying"], varying)

    def check_conditional(self, lab, zero):
        self.check_identity(lab)
        self.assertEqual(analyze(lab), zero)
        raw = []
        for sample in lab["samples"]:
            words = sample["header"] + sum(sample["visits"], []) + sample["restore"]
            self.assertEqual(sample["digest"], sha256(struct.pack(">124I", *words)).hexdigest())
            self.assertEqual(sample, decode_words(words, "hardware"))
            raw.append(words)
        varying = [dict(id=cid, index=i, values=list(v)) for (cid, i), v in
                   zip(DARK.keys, zip(*raw, strict=True), strict=True) if len(set(v)) > 1]
        self.assertEqual(lab["varying"], varying)
        if not zero["eligible"]:
            self.assertTrue(any(zero["failures"]))
            self.assertEqual(zero["outcome"], "inconclusive")
            self.assertEqual((zero["normal"], zero["silent"]), ([], []))
            return
        self.assertEqual(zero["strict_unresolved_controls"], [8] * 6)
        self.assertEqual(zero["failures"], [[]] * 6)
        for row in lab["samples"]:
            blank = [2521+i for i, r in enumerate(row["visits"]) if (r[2] & 1023) == 0]
            self.assertEqual(blank, [2522, 2524, 2525, 2527, 2530, 2532, 2533, 2535])
            self.assertEqual(row["failures"], [f"{cid} origin or phase" for cid in blank])
        for name, trio in (("normal", lab["samples"][:3]), ("silent", lab["samples"][3:])):
            self.assertEqual(zero[name], exhaustive_scores(trio))
            self.assertEqual(lab[name], contrast(trio))
            for score in lab[name]:
                self.assertEqual(score["interaction"]["verdict"], "invalid controls")

    def test_published_study(self):
        pair = json.loads(ARCHIVE.read_text())
        self.check_model(pair["model"])
        self.check_rejected(pair["rejected"])
        self.check_conditional(pair["hardware"], pair["zero"])
        self.assertIs(pair["zero"]["eligible"], True)
        self.assertEqual(pair["zero"]["outcome"], "conditional prediction supported")
        self.assertEqual(len(pair["hardware"]["varying"]), 16)
        for key in ("hardware", "rejected"):
            self.assertEqual(pair[key]["frames"], ["720x480"] * 6)
        for key in ("capture_commit", "capture_diff"):
            self.assertEqual(pair["rejected"][key], pair["hardware"][key])
        # Freeze ordered words after independent re-decoding. A coordinated
        # rewrite of observations and their derived summaries must also fail.
        models = [s for mode in ("default", "pipeline") for name in NAMES
                  for s in pair["model"]["profiles"][mode][name]["samples"]]
        for rows, expected in (
                (models, "a7f60c0ee480a05e0a0af28416f4afba9403265eb9933f5a495ae479896ff410"),
                (pair["hardware"]["samples"], "9bc696c50d346af4ffdff0fe41a4f47b3c59ae0c23efffd4060f6cd63e7d7e8e")):
            self.assertEqual(sha256(b"".join(bytes.fromhex(row["digest"]) for row in rows)).hexdigest(),
                             expected)

    def test_reject_corruption(self):
        # No physical observation is assumed by this synthetic drift test.
        from test_vidark import sample
        rows = [decode_words(sample(active=d), "hardware") for d in (3200, 3210, 3220, 0, -10, 20)]
        lab = dict(**SCOPE, group="next_vidark", frames=["720x480"]*6, rom_sha256=IMAGES,
                   capture_commit="a"*40, capture_diff="b"*64, samples=rows, normal=contrast(rows[:3]),
                   silent=contrast(rows[3:]), varying=[dict(id=cid, index=3,
                   values=[r["visits"][cid-2521][3] for r in rows]) for cid in (2523,2534)])
        self.check_hardware(lab)
        for keys in (("reset",), ("rom_sha256", 1), ("samples", 0, "digest"),
                     ("samples", 1, "visits", 5, 0), ("samples", 2, "unresolved_controls"),
                     ("normal", 1, "interaction", "paired", 2), ("silent", 0, "active", "verdict"),
                     ("varying", 0, "values", 0)):
            changed = deepcopy(lab)
            target = changed
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = 999
            with self.subTest(keys=keys), self.assertRaises(AssertionError):
                self.check_hardware(changed)
        bad = deepcopy(rows[0])
        bad["visits"][1][1] ^= 2 << 10
        words = bad["header"] + sum(bad["visits"], []) + bad["restore"]
        bad["digest"] = sha256(struct.pack(">124I", *words)).hexdigest()
        with self.assertRaises(AssertionError):
            self.check_sample(bad, "hardware")


if __name__ == "__main__":
    unittest.main()
