"""Reconstruct the archived word digests without any console images."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

from physical import cases
from run import EXPECTED

DATA = Path(__file__).resolve().parents[2] / "docs/validation"


def digest(words):
    return sha256(b"".join(w.to_bytes(4, "big") for w in words.values())).hexdigest()


class WarmEvidence(unittest.TestCase):
    def test_archived_pairs(self):
        with (DATA / "platform-model.csv").open() as f:
            model = {r["sha256"]: r for r in csv.DictReader(f)}
        profiles = json.loads((DATA / "platform-warm.json").read_text())["profiles"]
        self.assertEqual(len({p["group"] for p in profiles}), 11)
        self.assertEqual(sum(p["captures"] for p in profiles), 66)
        for p in profiles:
            group = p["group"]
            with self.subTest(group=group):
                self.assertEqual((p["reset"], p["captures"], len(p["frames"])), ("warm", 6, 6))
                keys = [(r["id"], r["index"]) for r in cases(group)]
                words = {k: EXPECTED[k] for k in keys}
                self.assertEqual(p["records"], len(words))
                pair = [model[h] for h in p["hashes"]]
                self.assertEqual([r["profile"] for r in pair], [group, group + "-silent"])
                for r in pair:
                    self.assertEqual(int(r["records"]), len(words))
                    self.assertEqual(r["words_sha256"], digest(words))
                for d in p["differences"]:
                    key = d["id"], d["index"]
                    self.assertTrue(p["discovery"])
                    self.assertEqual(words[key], d["model"])
                    self.assertNotEqual(d["model"], d["hardware"])
                    words[key] = d["hardware"]
                self.assertEqual(p["digest"], digest(words))
