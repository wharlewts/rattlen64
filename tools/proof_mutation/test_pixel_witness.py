"""Check the published model deltas against their frozen sample and proof outcomes."""
from hashlib import sha256
import json
import unittest

import pixel_witness as pixel

DELTA_SHA256 = "9f13cb89472100ed9204289ae75f4a29fad4c3229f3f54b19ff71fc75ab014b7"


def check(report):
    rows, excluded = pixel.sample()
    proofs = {r["id"]: r["proof"] for r in rows}
    if report["crates_sha256"] != pixel.TREE or report["witness_sha256"] != sha256(
            (pixel.HERE / "pixel_witness.rt").read_bytes()).hexdigest():
        raise ValueError("source identity changed")
    if report["base"] != pixel.EXPECTED or report["timeout_seconds"] != 300:
        raise ValueError("wrong control")
    results = report["results"]
    if excluded != report["excluded"] or results.keys() != proofs.keys() or len(results) != 75:
        raise ValueError("wrong sample")
    if report["summary"] != dict(changed=75, unchanged=0, timeout=0, error=0) or report["unresolved"] != 0:
        raise ValueError("wrong summary")
    for key, item in results.items():
        if item["proof"] != proofs[key] or item["status"] != "changed" or not item["changes"]:
            raise ValueError(f"unverified observation {key}")
        for name, value in item["changes"].items():
            if name not in pixel.EXPECTED or type(value) is not int or value == pixel.EXPECTED[name]:
                raise ValueError(f"invalid delta {key} {name}")
    if sha256(json.dumps(results, sort_keys=True, separators=(",", ":")).encode()).hexdigest() != DELTA_SHA256:
        raise ValueError("changed delta table")


class PixelWitnessTest(unittest.TestCase):
    def setUp(self):
        self.report = json.loads((pixel.HERE / "pixel-witness.json").read_text())

    def test_report(self):
        check(self.report)
        results = self.report["results"]
        self.assertEqual(self.report["excluded"], dict.fromkeys(("new-001", "new-002", "new-004"), "invalid"))
        self.assertEqual({k for k, r in results.items() if r["changes"].keys() == {"vi-even"}}, {"new-060"})
        self.assertEqual(sum(r["proof"] == "survived" for r in results.values()), 19)
        self.assertEqual(results["new-060"]["changes"]["vi-even"], 0)

    def test_tamper(self):
        for path, new in [(("base", "rdp-z"), 0), (("summary", "error"), 1),
                          (("results", "new-060", "proof"), "survived"),
                          (("results", "new-060", "changes", "vi-even"), 2),
                          (("results", "new-060", "changes"), {}),
                          (("excluded", "new-001"), "timeout")]:
            data = self.report
            for key in path[:-1]:
                data = data[key]
            old = data[path[-1]]
            data[path[-1]] = new
            with self.assertRaises(ValueError):
                check(self.report)
            data[path[-1]] = old

    def test_decoder(self):
        output = "".join(f"{key} {v}\n" for key, v in pixel.EXPECTED.items())
        self.assertEqual(pixel.decode(output), pixel.EXPECTED)
        for invalid in ("", output + "vi-even 1\n", output.replace("rdp-z", "rdp-other")):
            with self.assertRaises(ValueError):
                pixel.decode(invalid)


if __name__ == "__main__":
    unittest.main()
