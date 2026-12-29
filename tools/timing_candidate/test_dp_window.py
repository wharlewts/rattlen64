"""Keep per-step field changes separate from historical DP observations."""
from hashlib import sha256
import json
import unittest

import dp_window as dp


class DPTrace(unittest.TestCase):
    def test_early_read(self):
        self.assertEqual(sha256(dp.ARCHIVE.read_bytes()).hexdigest(),
                         "e692fea4de07ab3b274ad178698d0d8d30b4bbd7a05b7d97108b8673e9e5287f")
        report = json.loads(dp.ARCHIVE.read_bytes())
        changes = dp.score(report)
        self.assertEqual(len(changes), 5)
        for key, (cid, old, new, first, second) in changes.items():
            self.assertEqual(cid, dp.GROUPS[dp.profile(key)[5:]])
            self.assertIn(cid, (2561, 2621, 2761))
            self.assertTrue(cid != 2621 or "silent" in key)
            self.assertEqual((old, new), (96, 104) if cid == 2561 else (104, 96))
            for offset, clocks in ((old, first), (new, second)):
                self.assertEqual(clocks, [22,1,22,22] if offset == 96 else [23,1,23,22])
        rows = report["records"]["wait"]["obs-terminal-next_terminal-pipeline"]
        rows[0]["terminal"][-1] = 0
        with self.assertRaises(ValueError):
            dp.score(report)

    def test_history_join(self):
        archive = dp.HERE.parents[1]/"docs/validation/hourly-terminal.json"
        panel = json.loads(archive.read_bytes())
        record = panel["blocks"]["term:terminal"]
        self.assertEqual(panel["reset"], "warm")
        self.assertEqual(len(record["runs"]), 6)
        self.assertEqual(len({x["digest"] for x in record["runs"]}), 1)
        jobs = dp.ledger()
        self.assertEqual(record["rom_sha256"], [jobs["obs-terminal-next_terminal"+s+"-pipeline"]["image"]
                                                for s in ("", "-silent")])
