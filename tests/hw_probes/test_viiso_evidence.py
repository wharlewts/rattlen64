"""Reconstruct the frozen equal-span comparison from the public measurements."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import struct
import unittest

from viiso import STUDIES, contrast, decode_words, summarize


ARCHIVE = Path(__file__).resolve().parents[2] / "docs/validation/hourly-iso.json"
SCOPE = dict(domain="I_boot", reset="warm", memory_bytes=8388608, controllers="none")
RUNNER = "951c26368b4a9e90752ceac8f6de8bbe5f5f905782a2e20b522ac1cffea7c5f2"
IMAGES = {
    "160": ["b37919b47c66014ac59dc8ad4d5b3295d70718073cb0c455caa29b8995cd5019",
            "ca314ff5a1979f16c110a99f59136bc663197842e6ca0c7463d4ef43b6693ee3"],
    "240": ["69a6abed90f46d2befbcd03e5cb8d520b3ebcc13736c506b4cdd2e9d0a03109a",
            "276f64788c9b27274311a184cb7799ba329b824186000bd209d24c1239fde703"],
}
HARDWARE_DIGESTS = {
    "160": "9fd07f26e66867d80aa3c7edfb96e937b3d820a410ad7bb4051a67975906d358",
    "240": "2ab5b23a653b45840400363b10f9f73488647a7d6bafe151f3620d2e6838d940",
}
MODEL_DIGESTS = {
    "160": "7e3b6df3339ee20670891cbd41c8b6f481b3c4b3a212e8b45464b89204a0d604",
    "240": "1d945ee5d545759ba62152e3f6fa7d853ad9e9b7091a51fab68ad6be21f1936b",
}


def exhaustive(study, samples):
    """Use all 81 assignments rather than the production extrema calculation."""
    def score(sa, oa, sb, ob):
        return dict(wide=sa-oa, narrow=sb-ob, interaction=(sa-sb)-(oa-ob),
                    same_wide_minus_narrow=sa-sb, other_wide_minus_narrow=oa-ob)

    result = []
    for cpu, offsets in ((2, [3, 6, 4, 5]), (3, [14, 11, 13, 12])):
        cells = [[s["visits"][i-1][3] for s in samples] for i in offsets]
        paired = [score(*v) for v in zip(*cells, strict=True)]
        all_passes = [score(*v) for v in product(*cells)]
        row = dict(cpu_bank=cpu, cases=[study.base+i for i in offsets])
        for key in paired[0]:
            values = [r[key] for r in all_passes]
            if any(s["failures"] for s in samples):
                verdict = "invalid controls"
            elif min(values) > 256:
                verdict = "positive"
            elif max(values) < -256:
                verdict = "negative"
            elif max(map(abs, values)) <= 256:
                verdict = "inside band"
            else:
                verdict = "unresolved"
            row[key] = dict(paired=[r[key] for r in paired], bounds=[min(values), max(values)], verdict=verdict)
        result.append(row)
    return result


class EqualSpanEvidence(unittest.TestCase):
    def check_three(self, study, samples, scores, mode):
        self.assertEqual(len(samples), 3)
        for row in samples:
            words = row["header"] + sum(row["visits"], []) + row["restore"]
            self.assertEqual(len(words), 128)
            self.assertEqual(sha256(struct.pack(">128I", *words)).hexdigest(), row["digest"])
            decoded = decode_words(study, words, mode)
            if mode != "hardware":
                self.assertIs(type(row["steps"]), int)
                self.assertTrue(0 < row["steps"] <= 50_000_000)
                decoded["steps"] = row["steps"]
                self.assertFalse(decoded["failures"])
            self.assertEqual(decoded, row)
            if not row["failures"]:
                for visit in row["visits"]:
                    clocks = (visit[2] & 1023) - 108
                    increment = visit[2] >> 10
                    self.assertEqual(clocks*increment, 1024*int(study.name))
        if mode == "default":
            self.assertEqual(scores, [])
            return
        self.assertEqual(scores, contrast(study, samples))
        self.assertEqual(scores, exhaustive(study, samples))
        if mode == "pipeline":
            self.assertTrue(all(s["interaction"]["verdict"] == "inside band" for s in scores))

    def check_model(self, study, model):
        self.assertEqual(model["unique_nonces"], 12)
        self.assertEqual(set(model["profiles"]), {"default", "pipeline"})
        names = [study.group, study.group+"-silent"]
        combined = sha256()
        for mode in ("default", "pipeline"):
            profiles = model["profiles"][mode]
            self.assertEqual(set(profiles), set(names))
            for name, image in zip(names, IMAGES[study.name], strict=True):
                profile = profiles[name]
                self.assertIs(profile["discovery"], True)
                for key, value in dict(**SCOPE, mode=mode, profile=name, rom_sha256=image,
                                       max_steps=50_000_000, runner_sha256=RUNNER).items():
                    self.assertEqual(profile[key], value, key)
                self.check_three(study, profile["samples"], profile["contrasts"], mode)
                for sample in profile["samples"]:
                    combined.update(bytes.fromhex(sample["digest"]))
        self.assertEqual(combined.hexdigest(), MODEL_DIGESTS[study.name])

    def check_hardware(self, study, lab):
        for key, value in dict(**SCOPE, group=study.group, rom_sha256=IMAGES[study.name]).items():
            self.assertEqual(lab[key], value, key)
        self.assertRegex(lab["capture_commit"], r"^[0-9a-f]{40}\Z")
        self.assertRegex(lab["capture_diff"], r"^[0-9a-f]{64}\Z")
        self.assertEqual(lab["frames"], ["720x480"] * 6)
        samples = lab["samples"]
        self.check_three(study, samples[:3], lab["normal"], "hardware")
        self.check_three(study, samples[3:], lab["silent"], "hardware")
        for key, value in summarize(study, samples).items():
            self.assertEqual(lab[key], value, key)
        raw = [s["header"] + sum(s["visits"], []) + s["restore"] for s in samples]
        varying = []
        for i, (cid, index) in enumerate(study.keys):
            values = [row[i] for row in raw]
            if min(values) != max(values):
                varying.append(dict(id=cid, index=index, values=values))
        self.assertEqual(lab["varying"], varying)
        self.assertEqual(len(varying), 16)
        self.assertEqual([s["unresolved_controls"] for s in samples], [0]*6)
        self.assertEqual(lab["outcome"], "prediction supported")
        for score in lab["normal"] + lab["silent"]:
            self.assertGreater(score["interaction"]["bounds"][0], 256)
        combined = sha256(b"".join(bytes.fromhex(row["digest"]) for row in samples))
        self.assertEqual(combined.hexdigest(), HARDWARE_DIGESTS[study.name])

    def test_archived_experiments(self):
        data = json.loads(ARCHIVE.read_text())
        self.assertEqual(set(data), {"160", "240"})
        for key, study in STUDIES.items():
            with self.subTest(span=key):
                self.check_model(study, data[key]["model"])
                self.check_hardware(study, data[key]["hardware"])


if __name__ == "__main__":
    unittest.main()
