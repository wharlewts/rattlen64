"""Reject false positives in the cached mutation proof report."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from prove_cached import FAULTS, diagnose, run

FAILURE = "error: a lemma was not used — `grind` found no proof.\n  --> proofs/Lib.antt:91:3\n"
LIMIT = ("error: prove a part of the goal as a lemma of its own\n"
         "  --> proofs/Lib.antt:92:3\n  `grind` stopped at its own limit of ways\n")
END = "error: the theorem of `rattlen64_cache` failed, so nothing is proved\n"


class ProofControls(unittest.TestCase):
    def test_baseline_owner_and_status(self):
        ok = "      Proved `rattlen64_cache` (5 steps, 14.8s)\n"
        self.assertEqual(diagnose('cache', True, 0, ok), 'proved')
        for owner, code, out in [('n64', 0, ok), ('cache', 1, ok), ('cache', 0, ''),
                                 ('cache', 0, FAILURE + ok)]:
            with self.assertRaises(ValueError):
                diagnose(owner, True, code, out)

    def test_limit_separate_from_proof_failure(self):
        row = diagnose('cache', False, 101, FAILURE + LIMIT + END)
        self.assertEqual(row, dict(owner='cache', failed=[91], limits=[92]))

    def test_function_goal(self):
        text = ("error: `load` has goals that its tactic doesn't prove\n"
                "   --> src/lib.rt:14:1\n    goal returns, line 19 : condition\n")
        self.assertEqual(diagnose('cache', False, 101, text + END)['failed'], ['load'])

    def test_nonproof_diagnostics_fail_closed(self):
        for text in [LIMIT + END, FAILURE, END, FAILURE + END.replace('cache', 'n64'),
                     'error: unknown field\n' + FAILURE + END, FAILURE.replace('proofs', 'src') + END]:
            with self.subTest(log=text), self.assertRaises(ValueError):
                diagnose('cache', False, 101, text)
        for code in (0, 1, -9):
            with self.assertRaises(ValueError):
                diagnose('cache', False, code, FAILURE + END)

    def test_site_changed_or_duplicated(self):
        file, old, _, _ = FAULTS['bypass-hit']
        with TemporaryDirectory() as folder, patch('prove_cached.subprocess.run') as invoke:
            path = Path(folder) / file
            path.parent.mkdir(parents=True)
            for text in ('', old + old):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    run(Path(folder), 'bypass-hit', 1, None)
            invoke.assert_not_called()

    def test_recorded_inventory(self):
        report = json.loads(Path(__file__).with_name('cached-proof-results.json').read_text())
        witness = json.loads(Path(__file__).with_name('cached-results.json').read_text())
        self.assertEqual(report['tree'], witness['tree'])
        self.assertEqual(report['baseline'], dict(cache='proved', n64='proved'))
        self.assertEqual(len(report['faults']), 18)
        self.assertEqual(set(report['faults']), set(FAULTS))
        for name, row in report['faults'].items():
            self.assertEqual(row['owner'], FAULTS[name][0].split('/')[0])
            self.assertTrue(row['failed'])
            self.assertTrue(set(row['failed']).isdisjoint(row['limits']))
