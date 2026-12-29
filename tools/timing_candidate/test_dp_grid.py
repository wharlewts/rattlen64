"""Recheck the fixed DP selection, a separate clock model and the full historical grid."""
from collections import Counter
from hashlib import sha256
import json
import unittest

import dp_fit as fit
import dp_grid as grid


def simulate(group, capacity, startup, service, length):
    """Tick by tick. A slot released this tick cannot start a new transfer until the next."""
    received, done = [], []
    age = transit = 0
    for tick in range(1, startup+length*(service+group*2)+1):
        busy = len(received)-len(done)
        if busy:
            age += 1
            if age == service:
                done.append(tick)
                age = 0
        if len(done) == length:
            break
        batch = min(group, length-len(received))
        if tick > startup and batch and busy+batch <= capacity:
            transit += 1
            if transit == 2*batch:
                received.extend([tick]*batch)
                transit = 0
    return received, done


class Grid(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = json.loads(fit.ARCHIVE.read_bytes())
        cls.report = fit.fit(cls.panel)
        cls.grid = json.loads(grid.GRID.read_bytes())

    def test_ties(self):
        self.assertEqual(sha256(fit.ARCHIVE.read_bytes()).hexdigest(),
                         "946b5ece4c05a48c6aa1e5610cfee55531634d21d779c9f1c8a4a98a2e77cb87")
        self.assertEqual(self.report["chosen"], (2,26,23,42))
        self.assertEqual(self.report["histogram"][0], 11)
        self.assertEqual(sum(self.report["histogram"].values()), 28611)
        self.assertEqual(set(self.report["tied"]),
                         {(2,26,s,n) for s in (23,24) for n in range(42,71-s)})
        for config in self.report["tied"] + [(4,16,18,32), (1,32,23,64)]:
            for length in (1,25,26,27,70,78):
                self.assertEqual(simulate(*config,length), fit.timeline(*config,length))

    def test_every_comparison(self):
        self.assertEqual(sha256(grid.GRID.read_bytes()).hexdigest(),
                         "818b4f4ab00e9f498bfbc5a86b5a6cadf749dffe9bb8159474ed9e04dbe0f1c1")
        results = grid.evaluate(self.grid, self.report["tied"])
        self.assertEqual(Counter(row["errors"] for row in results.values()), {50:20,8:2})
        for key, row in results.items():
            self.assertTrue(all(row["checks"].values()))
            self.assertEqual(row["calibration"], 0)
            self.assertEqual(row["joint"], row["errors"]-1)
            self.assertEqual(row["changes"]["fixed"], 481-row["errors"])
            self.assertEqual(row["changes"]["introduced"], 0)
            self.assertEqual(row["errors"] == 8, key.endswith("-23-47"))
            self.assertEqual(row["primary"], key.endswith("-23-42"))

    def test_wrong_scope(self):
        with self.assertRaises(ValueError):
            fit.observations(dict(self.panel, traces={}))
        with self.assertRaises(ValueError):
            grid.evaluate(dict(self.grid, entries={}), self.report["tied"])
