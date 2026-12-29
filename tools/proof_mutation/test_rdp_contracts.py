"""Offline consistency of the three source versions and the two RDP edit panels."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest

import rdp_contracts as panel


class ContractArchive(unittest.TestCase):
    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            results = panel.verify(panel.HERE.parents[1]/"crates", Path(tmp))
        expected = {"release": (49, 10), "candidate": (68, 15), "final": (68, 21)}
        for key, (prior, new) in expected.items():
            old = results[key]["historical"]
            self.assertEqual({k for k, v in old.items() if v == "invalid"},
                             {"new-001", "new-002", "new-004"})
            self.assertEqual(Counter(old.values()), Counter(killed=prior, survived=68-prior, invalid=3))
            self.assertEqual(Counter(results[key]["transfer"].values()),
                             Counter(killed=new, survived=21-new))
        survivors = {k for k, v in results["candidate"]["transfer"].items() if v == "survived"}
        self.assertEqual(survivors, {f"rdp-T{i:02}" for i in (5, 10, 11, 12, 13, 18)})

    def test_cannot_remove_a_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"crates"
            (root/"rdp/src").mkdir(parents=True)
            (root/"rdp/src/cmd.rt").write_text("    self.clock = 0;\n")
            with self.assertRaisesRegex(ValueError, "postcondition"):
                panel.previous(root, Path(tmp)/"prev", {"cmd": [(0, 1)]})
