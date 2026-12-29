"""Replay the published geometry archive without images, private captures or a runner."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import unittest

from viwidth import STUDIES, contrast, decode_words, summarize


ARCHIVE = Path(__file__).resolve().parents[2] / "docs/validation/hourly-span.json"
SCOPE = dict(domain="I_boot", reset="warm", memory_bytes=8388608, controllers="none")
RUNNER = "951c26368b4a9e90752ceac8f6de8bbe5f5f905782a2e20b522ac1cffea7c5f2"
IMAGES = {
    "width": ["f66a27132cc596d8768fafb2c27b30ed62a07a893558a5974f4aae66ac635104",
              "f62598dbab26504183a4bc2e4320f35152e770b66102730f101b5e3fbfe67808"],
    "scale": ["8b08f0c3e83a60b8bb9eab9a5b4c5cf99814b9429a6f6ee1e08c2a5f864fc739",
              "2911d0d6af5872f8f6c4e0b5532c57520da7556d4302c2564c09d43f1d5f9307"],
}
HARDWARE_DIGESTS = {
    "width": "407303286ccc74f613acd9fef54ea6ab87627eb18c59fd500cfd69ff407c83d8",
    "scale": "87f27503a64a8407d67c60a740eedd8de2b6cd967ebb26ca87685a1d90e0b4c5",
}
MODEL_DIGESTS = {
    "width": "1b3043724405e4892f1f83652e38295f8c5be9ec04e59aa42b8905aef19eb9c5",
    "scale": "418da24d47d1f63396a92ebf8d4d21454973b5e1cd6261a440b33d37bd449ea8",
}


def independently_score(study, rows):
    """Signed column extrema, independent of the scorer's Cartesian enumeration."""
    result = []
    for cpu, cases in ((2, [3, 6, 4, 5]), (3, [14, 11, 13, 12])):
        cells = [[r["visits"][i-1][3] for r in rows] for i in cases]
        scores = dict(cpu_bank=cpu, cases=[study.base+i for i in cases])
        for name, coefficients in (("full", [1,-1,0,0]), ("reduced", [0,0,1,-1]),
                                   ("interaction", [1,-1,-1,1]), ("same_full_minus_reduced", [1,0,-1,0]),
                                   ("other_full_minus_reduced", [0,1,0,-1])):
            terms = [[c*v for v in column] for c, column in zip(coefficients, cells, strict=True)]
            paired = list(map(sum, zip(*terms, strict=True)))
            low, high = sum(map(min, terms)), sum(map(max, terms))
            if any(s["failures"] for s in rows):
                verdict = "invalid controls"
            elif low > 1024:
                verdict = "positive"
            elif high < -1024:
                verdict = "negative"
            elif max(abs(low), abs(high)) <= 1024:
                verdict = "inside band"
            else:
                verdict = "unresolved"
            scores[name] = dict(paired=paired, bounds=[low, high], verdict=verdict)
        result.append(scores)
    return result


class GeometryEvidence(unittest.TestCase):
    def check_trio(self, study, rows, scores, mode):
        self.assertEqual(len(rows), 3)
        for row in rows:
            words = row["header"] + sum(row["visits"], []) + row["restore"]
            self.assertEqual(len(words), 128)
            self.assertEqual(sha256(struct.pack(">128I", *words)).hexdigest(), row["digest"])
            decoded = decode_words(study, words, mode)
            if mode != "hardware":
                self.assertIs(type(row["steps"]), int)
                self.assertTrue(0 < row["steps"] <= 50_000_000)
                decoded["steps"] = row["steps"]
                self.assertEqual(decoded["failures"], [])
            self.assertEqual(decoded, row)
        if mode == "default":
            self.assertEqual(scores, [])
        else:
            self.assertEqual(scores, independently_score(study, rows))
            self.assertEqual(scores, contrast(study, rows))
        if mode == "pipeline":
            for result in scores:
                for key in ("full", "reduced", "interaction", "same_full_minus_reduced", "other_full_minus_reduced"):
                    self.assertEqual(result[key]["verdict"], "inside band")

    def check_model(self, study, model):
        self.assertEqual(model["unique_nonces"], 12)
        self.assertEqual(set(model["profiles"]), {"default", "pipeline"})
        names = [study.group, study.group+"-silent"]
        combined = sha256()
        for mode in ("default", "pipeline"):
            profiles = model["profiles"][mode]
            self.assertEqual(set(profiles), set(names))
            for name, image in zip(names, IMAGES[study.name], strict=True):
                row = profiles[name]
                self.assertIs(row["discovery"], True)
                for key, value in dict(**SCOPE, mode=mode, profile=name, rom_sha256=image,
                                       max_steps=50_000_000, runner_sha256=RUNNER).items():
                    self.assertEqual(row[key], value, key)
                self.check_trio(study, row["samples"], row["contrasts"], mode)
                for sample in row["samples"]:
                    combined.update(bytes.fromhex(sample["digest"]))
        self.assertEqual(combined.hexdigest(), MODEL_DIGESTS[study.name])

    def check_hardware(self, study, lab):
        for key, value in dict(**SCOPE, group=study.group, rom_sha256=IMAGES[study.name]).items():
            self.assertEqual(lab[key], value, key)
        self.assertRegex(lab["capture_commit"], r"^[0-9a-f]{40}\Z")
        self.assertRegex(lab["capture_diff"], r"^[0-9a-f]{64}\Z")
        self.assertEqual(lab["frames"], ["720x480"] * 6)
        samples = lab["samples"]
        self.check_trio(study, samples[:3], lab["normal"], "hardware")
        self.check_trio(study, samples[3:], lab["silent"], "hardware")
        for key, value in summarize(study, samples).items():
            self.assertEqual(lab[key], value, key)
        words = [s["header"] + sum(s["visits"], []) + s["restore"] for s in samples]
        varying = []
        for i, (cid, index) in enumerate(study.keys):
            values = [row[i] for row in words]
            if min(values) != max(values):
                varying.append(dict(id=cid, index=index, values=values))
        self.assertEqual(varying, lab["varying"])
        self.assertEqual(len(varying), 16)
        self.assertEqual(lab["outcome"], "prediction supported")
        self.assertEqual([s["unresolved_controls"] for s in samples], [0]*6)
        combined = sha256(b"".join(bytes.fromhex(s["digest"]) for s in samples))
        self.assertEqual(combined.hexdigest(), HARDWARE_DIGESTS[study.name])
        reduced = "inside band" if study.name == "width" else "positive"
        for score in lab["normal"] + lab["silent"]:
            self.assertEqual(score["full"]["verdict"], "positive")
            self.assertEqual(score["interaction"]["verdict"], "positive")
            self.assertEqual(score["reduced"]["verdict"], reduced)

    def test_archived_experiments(self):
        data = json.loads(ARCHIVE.read_text())
        self.assertEqual(set(data), {"width", "scale"})
        for key, study in STUDIES.items():
            with self.subTest(study=key):
                self.check_model(study, data[key]["model"])
                self.check_hardware(study, data[key]["hardware"])


if __name__ == "__main__":
    unittest.main()
