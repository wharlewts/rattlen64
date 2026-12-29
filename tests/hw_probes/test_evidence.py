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


class FollowupEvidence(unittest.TestCase):
    """Check archived output, including intentionally unresolved hardware rows."""

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((DATA / "platform-followup.json").read_text())
        cls.model = {}
        for tag in ("baseline", "corrected"):
            with (DATA / f"platform-{tag}.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            cls.model[tag] = {r["sha256"]: r for r in rows}

    def words(self, p, tag="corrected"):
        group = p["group"]
        self.assertEqual((p["reset"], p["captures"], p["frame"]), ("warm", 6, "720x480"))
        pair = [self.model[tag][h] for h in p["hashes"]]
        self.assertEqual([r["profile"] for r in pair], [group, group + "-silent"])
        words = {(r["id"], r["index"]): EXPECTED[r["id"], r["index"]] for r in cases(group)}
        self.assertEqual(len(words), p.get("records", 61))
        # Reconstruct the original audio predictions before applying the
        # console observations. The other profiles have identical predictions.
        if tag == "baseline" and group in ("next_fifo", "next_queue"):
            for cid, i, old, observed in p["differences"]:
                self.assertEqual(words[cid, i], observed)
                words[cid, i] = old
        for r in pair:
            self.assertEqual(int(r["records"]), len(words))
            self.assertEqual(r["words_sha256"], digest(words))
        return words

    def test_stable_pairs(self):
        before = self.data["initial"]["profiles"]
        after = self.data["corrected"]["profiles"]
        self.assertEqual((len(before), len(after)), (10, 2))
        self.assertEqual(sum(p["records"] for p in before), 849)
        self.assertEqual(sum(len(p["differences"]) for p in before), 103)
        for p in before:
            words = self.words(p, "baseline")
            for cid, i, old, observed in p["differences"]:
                self.assertEqual(words[cid, i], old)
                self.assertNotEqual(old, observed)
                words[cid, i] = observed
            self.assertEqual(digest(words), p["digest"])
        earlier = {p["group"]: p["digest"] for p in before}
        self.assertEqual({p["group"] for p in after}, {"next_queue", "next_fifo"})
        for p in after:
            self.assertFalse(p["differences"])
            self.assertEqual(earlier[p["group"]], p["digest"])
            self.assertEqual(digest(self.words(p)), p["digest"])

    def test_si_conditions(self):
        import si
        measured = next(p for p in self.data["initial"]["profiles"] if p["group"] == "next_si")
        self.assertEqual(set(self.data["si_study"]), {"default", "both", "sticky", "pak"})
        for fixture, expected in self.data["si_study"].items():
            values = {k: si.predicted(*k, word, fixture) for k, word in si.EXPECTED.items()}
            self.assertEqual(digest(values), expected)
            self.assertEqual(expected == measured["digest"], fixture == "both")

    def test_drifting_pair(self):
        p = self.data["placement"]["profile"]
        self.assertTrue(p["drift"])
        self.assertEqual(len(p["runs"]), 6)
        model = self.words(p)
        observations = []
        for sample in p["runs"]:
            words = model.copy()
            self.assertEqual(len(sample["ip2_by_case"]), 6)
            for cid, bits in enumerate(sample["ip2_by_case"], 1340):
                self.assertRegex(bits, "^[01]{10}$")
                for index, bit in enumerate(bits):
                    words[cid, index] |= int(bit) << 10
            self.assertEqual(digest(words), sample["digest"])
            observations.append(words)
        drift = []
        for cid, index in model:
            values = [w[cid, index] for w in observations]
            if len(set(values)) > 1:
                drift.append(dict(id=cid, index=index, values=values))
        self.assertTrue(drift)
        self.assertEqual(drift, p["varying"])
