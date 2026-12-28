"""Kernel evidence checks independent of Rattle or the external corpus."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from replay_core import CRATES, tree_digest, verify_output


class ReplayTests(unittest.TestCase):
    paths = [Path("/root/console.theorem.cache"), Path("/root/checked_logic")]
    counts = {str(paths[0]): 3, str(paths[1]): 4}
    summary = ('"{}": {} modules checked; not checked: 0 files with statements alone, '
               '2 second files with the same items; not read: 0 other files\n')

    def report(self):
        rows = "".join(self.summary.format(path, i + 1) for i, path in enumerate(self.paths))
        return "kernel: new\n" + rows + "kernel: proved\n" + rows + "passed\n"

    def test_both(self):
        self.assertEqual(verify_output(self.report(), self.paths, self.counts),
                         {"console.theorem.cache": 1, "checked_logic": 2})

    def test_reject_incomplete(self):
        log = self.report()
        for bad in (log.split("kernel: proved")[0] + "passed\n", log.replace("passed", "refused"),
                    log.replace("0 files with statements", "1 file with statements"),
                    log.replace("1 modules", "0 modules"), log.replace("2 modules", "0 modules"),
                    log.replace("1 modules", "2 modules", 1),
                    log.replace("checked_logic", "unrelated"), log.replace("proved", "new")):
            with self.subTest(log=bad), self.assertRaises(ValueError):
                verify_output(bad, self.paths, self.counts)

    def test_agreement_does_not_override_input_counts(self):
        with self.assertRaisesRegex(ValueError, "file inventory mismatch"):
            verify_output(self.report().replace("2 second files", "1 second file"), self.paths, self.counts)
        # Every kernel accounted for the files but none proved a fresh logic module.
        empty = self.report().replace("2 modules", "0 modules")
        with self.assertRaisesRegex(ValueError, "no modules checked"):
            verify_output(empty, self.paths, {str(self.paths[0]): 3, str(self.paths[1]): 2})

    def test_console_inventory_and_digest(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in CRATES:
                (root / name).mkdir()
                (root / name / "Rattle.json").write_text("{}")
            initial = tree_digest(root)
            (root / "bits/target").mkdir()
            (root / "bits/target/cache").write_text("ignored")
            loader = root / "loader_protocol"
            loader.mkdir()
            manifest = loader / "Rattle.json"
            manifest.write_text('{"name":"rattlen64_loader_protocol"}')
            self.assertEqual(initial, tree_digest(root))
            (root / "bits/lib.rt").write_text("changed")
            self.assertNotEqual(initial, tree_digest(root))
            manifest.write_text('{"name":"unknown"}')
            with self.assertRaisesRegex(ValueError, "loader protocol"):
                tree_digest(root)
            loader.rename(root / "other")
            with self.assertRaisesRegex(ValueError, "inventory mismatch"):
                tree_digest(root)
            (root / "other/Rattle.json").unlink()
            (root / "bits/Rattle.json").unlink()
            with self.assertRaisesRegex(ValueError, "inventory mismatch"):
                tree_digest(root)
