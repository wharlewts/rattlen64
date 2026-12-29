"""Check all four corner intervals and both orders of differencing."""
from copy import deepcopy
from hashlib import sha256
from itertools import product
import unittest

import position_effects as p


class CrossoverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = p.read(p.ARCHIVE)
        cls.rows = p.cells(cls.report)

    def test_scores(self):
        self.assertEqual(sha256(p.ARCHIVE.read_bytes()).hexdigest(),
                         "fce4e925bced421921775f720ba4c532ff3e95d269d6c672ca6c3e6938581a88")
        result = p.score(self.rows)
        self.assertEqual(result["unresolved_hardware"], 144)
        for name, row in result["corners"].items():
            self.assertEqual(row["hits"], 119 if name == "elf_observer" else 120)
            self.assertEqual(row["unscored"], 24)
        self.assertEqual(result["focus"]["effects"]["interaction"], [823, 823])
        self.assertEqual(result["effects"]["interaction"], dict(positive=62, negative=68, touches_zero=14))

    def test_independent_endpoints(self):
        for item in self.rows:
            c = item["corners"]
            values = [(d-c1)-(b-a) for a,b,c1,d in product(c["stub_plain"], c["stub_observer"],
                                                             c["elf_plain"], c["elf_observer"])]
            self.assertEqual(item["effects"]["interaction"], [min(values), max(values)])

    def test_invalid_panels(self):
        for key in ("meta", "digest", "trials"):
            report = deepcopy(self.report)
            report[key] = {}
            with self.assertRaises(ValueError):
                p.cells(report)

    def test_non_disjoint(self):
        self.assertEqual(p.subtract([-1, 12], [12, 20]), [-21, 0])
        self.assertEqual(p.subtract([1, 10], [-10, 0]), [1, 20])
