"""Exercise the historical join, both prefixes, and the mismatch bound without model binaries."""
from copy import deepcopy
from itertools import product
import unittest

import triage as t


class Triage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archives = t.history()
        cls.rows = t.classify(t.read(t.log.REVIEW, t.REVIEW), t.log.ledger(), cls.archives)
        cls.by_id = {r["job"]:r for r in cls.rows}

    def test_all_jobs(self):
        report = t.summary(self.rows)
        for side, missing, misses, contrary, mixed, count, floor in (
                ("overlap",3864,1161,37,2,16,241), ("wait",3872,1224,36,3,17,182)):
            self.assertEqual(report[side], dict(cold_stops=40, cold_unobserved=missing,
                discoveries=40, warm_errors=misses, samples=276, positive_floors=count,
                total_floor=floor, history=dict(contrary=contrary, mixed=mixed, supported=1)))
        for row in self.rows:
            for side in t.SIDES:
                result = row[side]
                if row["warm"]:
                    self.assertEqual(result["unobserved"], 0)
                    self.assertEqual(result["samples"], len(row["sources"]))
                else:
                    self.assertEqual(result["status"], "cutoff")
                    self.assertNotIn("floor", result)
                    self.assertEqual(row["sources"], [])
        with self.assertRaises(ValueError):
            t.summary([*self.rows[:-1],self.rows[0]])

    def test_changes_and_exceptions(self):
        cold = self.by_id["build-next_repeat-pipeline"]
        self.assertEqual([cold[s]["seen"] for s in t.SIDES],[4,2])
        swap = self.by_id["obs-swap-next_swap-pipeline"]
        self.assertEqual(swap["overlap"]["status"], "contrary")
        self.assertEqual(swap["wait"]["observed"], {"01010602":2,"01010202":1})
        for side in t.SIDES:
            paused = self.by_id["obs-paused-next_paused-silent-pipeline"][side]
            self.assertEqual(paused["observed"], {"40000040":1,"40000000":2})
            zero = self.by_id["obs-zero-next_zero-silent-pipeline"][side]
            self.assertEqual((zero["status"],zero["floor"]),("supported",1))

    def test_archive_rejection(self):
        row = self.by_id["obs-sp-next_sp-pipeline"]
        for mutation in ("status","image","delta","missing","observer"):
            d = deepcopy(self.archives["architecture-initial"])
            b = d["blocks"]["sp"]
            if mutation == "status":
                d["reset"] = "cold"
            elif mutation == "image":
                b["rom_sha256"].reverse()
            elif mutation == "delta":
                d["outputs"][b["runs"][0]["digest"]][0][-1] ^= 1
            elif mutation == "missing":
                b["runs"].pop()
            else:
                b["runs"][0]["silent"] = True
            with self.assertRaises(ValueError):
                t.samples(row["group"],row["image"],False,{"initial":d})

    def test_exhaustive_four_word_bound(self):
        expected = dict.fromkeys(range(4), 0)
        for observed in product(range(3),repeat=4):
            actual = dict(enumerate(observed))
            minima = {}
            for candidate in product(range(3), repeat=4):
                errors = [i for i,v in enumerate(candidate) if v]
                if errors:
                    key = errors[0],len(errors)
                    n = sum(a!=b for a,b in zip(candidate,observed))
                    minima[key] = min(n,minima.get(key,4))
            for k,value in minima.items():
                self.assertEqual(t.lower_bound(expected,actual,*k),value)

    def test_published_table(self):
        doc = (t.log.HERE/"triage.md").read_text()
        self.assertEqual(doc.count("\n|"), 42)
        self.assertIn("\n".join(t.table(self.rows)),doc)
