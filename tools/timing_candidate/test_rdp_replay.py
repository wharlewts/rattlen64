"""Check the public matrix identity. Full redecoding requires private model output."""
from hashlib import sha256
import json
import unittest
from rdp_replay import ARCHIVE, summary


class ReplayTests(unittest.TestCase):
    def test_matrices(self):
        raw = ARCHIVE.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "72958243591e6b69b883033393de70e57b23856d170d538246d285e33073d459")
        report = json.loads(raw)
        result = summary(report)
        self.assertEqual(result["release_jobs"], 336)
        self.assertEqual(result["original_timing_vs_release"], {"cold-pipeline": 98, "warm-pipeline": 70})
        for key in ("overlap", "wait"):
            self.assertEqual(result[key], {"ValueError": 40, "run.FailedObservation": 40, "pass": 256})
        report["release"].popitem()
        with self.assertRaises(ValueError):
            summary(report)
