"""Systemtest regression evidence must be complete and mode-specific."""
from pathlib import Path
import tempfile
import unittest

from compare_matrix import changes, occurrences
from systemtest_matrix import GROUPS, IMAGES, outcome, prepare_source


HEADER = "RATTLEN64_PIPELINE enabled\n"
ROW = "Finished in 0.01s. CP0-hazards: Failed 0 of 5 tests (100% success rate)\n"
END = "NEMU64_DONE reason=emux_exit steps=27 final_pc=0x00000000\n"


class MatrixTests(unittest.TestCase):
    def test_repeated_argument_labels(self):
        a = "Test 'loop' with '(1,2)' failed: old value\n"
        b = "Test 'loop' with '(2,1)' failed with exception: Int\n"
        result = changes(occurrences(a * 2), occurrences(a + b * 3), occurrences(a + b))
        self.assertEqual(result, dict(original=2, experiment=4, introduced=3,
                                      still_introduced=1, resolved=1, remaining=1,
                                      new=1, current=2))

    def test_groups(self):
        self.assertEqual(set(IMAGES), set(GROUPS["everything"]))
        self.assertEqual(sum(sum(IMAGES[n][2].values()) for n in GROUPS["historical"]), 1637)
        self.assertEqual(sum(IMAGES["all"][2].values()), 6390)
        self.assertEqual(sum(IMAGES["all-quick"][2].values()), 6395)
        self.assertEqual(sum(IMAGES["all-rdp"][2].values()), 6407)
        for _, _, _, sha in IMAGES.values():
            self.assertRegex(sha, "^[a-f0-9]{64}$")

    def test_unmodified_and_control_use_the_same_assertions(self):
        for name in ("cop0hazard_only", "restore-compare"):
            self.assertEqual(outcome(name, HEADER + ROW + END)["status"], "PASS")
            failed = (HEADER + "Test 'interrupt' failed: Cause\n"
                      + ROW.replace("0 of", "1 of").replace("100%", "80%") + END)
            self.assertEqual(outcome(name, failed)["status"], "FAIL")

    def test_no_false_green(self):
        ok = HEADER + ROW + END
        for log in (ROW + END, ok.replace("5 tests", "4 tests"), ok.replace("emux_exit", "budget"),
                    ok.replace("27", "200000001"), ok.replace("27", "0"),
                    ok + END, HEADER + "Test 'x' failed with exception: Int\n" + ROW + END,
                    ok + "NEMU64_ERROR", ok.replace("0 of", "1 of")):
            with self.subTest(log=log), self.assertRaises(ValueError):
                outcome("cop0hazard_only", log)

    def test_source_control_refuses_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            module = tree / "src/tests/cop0/mod.rs"
            module.parent.mkdir(parents=True)
            module.write_text("                set_count(backup_count);")
            with self.assertRaises(ValueError):
                prepare_source(tree, "restore-compare")
            prepare_source(tree, "cop0hazard_only")
            self.assertNotIn("set_compare", module.read_text())
