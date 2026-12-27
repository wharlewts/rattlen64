"""Kernel evidence checks independent of Rattle or the external corpus."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from replay_core import tree_digest, verify_output


class ReplayTests(unittest.TestCase):
    paths = [Path("/root/console.theorem.cache"), Path("/root/checked_logic")]
    summary = ('"{}": {} modules checked; not checked: 0 files with statements alone, '
               '2 second files with the same items; not read: 0 other files\n')

    def report(self):
        rows = "".join(self.summary.format(path, i + 1) for i, path in enumerate(self.paths))
        return "kernel: new\n" + rows + "kernel: proved\n" + rows + "passed\n"

    def test_both(self):
        self.assertEqual(verify_output(self.report(), self.paths),
                         {"console.theorem.cache": 1, "checked_logic": 2})

    def test_reject_incomplete(self):
        log = self.report()
        for bad in (log.split("kernel: proved")[0] + "passed\n", log.replace("passed", "refused"),
                    log.replace("0 files with statements", "1 file with statements"),
                    log.replace("1 modules", "0 modules"), log.replace("1 modules", "2 modules", 1),
                    log.replace("checked_logic", "unrelated"), log.replace("proved", "new")):
            with self.subTest(log=bad), self.assertRaises(ValueError):
                verify_output(bad, self.paths)

    def test_digest_ignores_targets_only(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "target").mkdir()
            initial = tree_digest(root)
            (root / "target/cache").write_text("ignored")
            self.assertEqual(initial, tree_digest(root))
            (root / "lib.rt").write_text("changed")
            self.assertNotEqual(initial, tree_digest(root))
