"""Host-only checks for the proof and smoke test gates."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from audit_proofs import strip_antt_comments_and_strings, CRATES, MUTANTS, audit_verdict, classify_mutant_refusal


ROOT = Path(__file__).resolve().parents[2]


class AuditTests(unittest.TestCase):
    def test_partial_audits_cannot_certify_all_checks(self):
        partial = audit_verdict(True, {"skipped": True})
        self.assertTrue(partial["requested_checks_passed"])
        self.assertFalse(partial["overall_passed"])
        self.assertFalse(audit_verdict(False, {"skipped": True})["requested_checks_passed"])
        full = dict(all_killed=True, mutants_total=len(MUTANTS), mutants_killed=len(MUTANTS))
        self.assertTrue(audit_verdict(True, full)["overall_passed"])
        full["mutants_killed"] -= 1
        self.assertFalse(audit_verdict(True, full)["requested_checks_passed"])

    def test_quoted_comment_marker(self):
        source = 'val "--" axiom -- sorry\n"admit" proof'
        self.assertEqual(strip_antt_comments_and_strings(source).split(), ["val", "axiom", "proof"])

    def test_inventory(self):
        crates = {p.parent.name for p in (ROOT / "crates").glob("*/Rattle.json")}
        self.assertCountEqual(CRATES, crates)
        self.assertCountEqual((m.crate for m in MUTANTS), [*crates, "rdp", "cache", "bits", "bus", "rsp", "n64"] + ["cop0_tlb"] * 7)
        for m in MUTANTS:
            source = (ROOT / "crates" / m.crate / m.rel_path).read_text()
            self.assertEqual(source.count(m.original), 1, m.mutant_id)

    def test_refusal_requires_a_goal_and_the_right_crate(self):
        goal = "error: `mem-repeat_partial_double` has goals that its tactic doesn't prove"
        failed = "error: the theorem of `rattlen64_n64` failed, so nothing is proved"
        proof = goal + "\n" + failed
        self.assertTrue(classify_mutant_refusal(101, proof, "n64")[0])
        self.assertFalse(classify_mutant_refusal(101, proof, "bus")[0])
        self.assertFalse(classify_mutant_refusal(0, proof, "n64")[0])
        for output in (goal, failed, "Proving rattlen64_n64\nerror: mismatched types",
                       "process panicked: shift bounds", "error: No such file or directory"):
            self.assertFalse(classify_mutant_refusal(1, output, "n64")[0])

    def test_cache_goal_diagnostic(self):
        failed = "error: the theorem of `rattlen64_cache` failed, so nothing is proved"
        goal = ("error: `omega`: the part `.1` of the goal does not follow from what it read. "
                "All of that holds, and the part fails, at `known.args.paddr` = 16")
        proof = goal + "\n" + failed
        self.assertTrue(classify_mutant_refusal(101, proof, "cache")[0])
        for bad in (goal, failed, proof + "\nerror: mismatched types",
                    proof.replace("known.args.paddr", "unrelated"), "error: `omega`: timeout\n" + failed):
            self.assertFalse(classify_mutant_refusal(101, bad, "cache")[0])
        self.assertFalse(classify_mutant_refusal(1, proof, "cache")[0])
        self.assertFalse(classify_mutant_refusal(101, proof, "bus")[0])

    def test_vector_identity_failure_requires_witness(self):
        output = """error: explicit tactic `grind` found no proof.
53 | grind (default_tactic, bit_and-two-pow-sub-one 6 known.args.word)
the goal fails, where it asks for equality, at `known.args.word` = `55`
error: the theorem of `rattlen64_rsp` failed, so nothing is proved"""
        self.assertTrue(classify_mutant_refusal(101, output, "rsp")[0])
        for bad in (output.replace("55", "54"), output.replace("default_tactic", "other"),
                    output + "\nerror: syntax failure"):
            self.assertFalse(classify_mutant_refusal(101, bad, "rsp")[0])

    def test_smoke_propagates_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner = Path(tmp) / "cargo-rattle"
            env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"])
            for line, code, success in [
                ("PIF_SMOKE ALL 7/7 PASSED", 0, True),
                ("ALL_CPU_SMOKE_TESTS_PASSED", 0, True),
                ("PIF_SMOKE FAILED", 0, False),
                ("PIF_SMOKE ALL 7/7 PASSED", 1, False),
                ("", 0, False),
            ]:
                runner.write_text(f"#!/bin/sh\necho '{line}'\nexit {code}\n")
                runner.chmod(0o755)
                result = subprocess.run(["make", "smoke", "SMOKE_TOOLS=tools/pif_smoke"],
                                        cwd=ROOT, env=env, capture_output=True)
                self.assertEqual(result.returncode == 0, success, line)
