"""Mutation sites and finite arithmetic projection of the local queue invariant."""
import unittest
import dp_queue as base
import dp_queue_mmio as q


class QueueMMIO(unittest.TestCase):
    def test_overlay(self):
        patch = (q.HERE/"dp_queue_mmio.patch").read_text()
        src,proof = patch.split("--- a/crates/n64/proofs/Invariants.antt")
        self.assertEqual(sum(s.lstrip("+ ").startswith("ensures") for s in src.splitlines()
                             if s.startswith("+")),5)
        self.assertIn("loop-_step = λ now.",proof)
        self.assertIn("rdp_ops-rdp_run_commands-given",proof)
        for field in ("dp_depth","dp_age","dp_bits"):
            self.assertIn(f"now.n64.old.{field} ≡ now.args.n64.old.{field}",proof)
        for hunk in src.split("@@\n")[1:]:
            lines = hunk.split("\n@@")[0].splitlines()
            old = "\n".join(s[1:] for s in lines if s.startswith("-"))
            new = "\n".join(s[1:] for s in lines if s.startswith("+"))
            self.assertEqual(base.executable(old),base.executable(new+"\n"))

    def test_control_targets(self):
        prior = q.runner.TREE,q.runner.FAULTS
        with q.configured():
            for case,(name,old,new) in q.FAULTS.items():
                self.assertEqual(q.runner.mutate(old,case),new)
                with self.assertRaises(ValueError):
                    q.runner.mutate(old+old,case)
                log = (f"error: `rdp_ops-{name}` has goals that its tactic doesn't prove\n"
                       "  goal returns, line 56\n"
                       "error: the theorem of `rattlen64_n64` failed, so nothing is proved\n")
                self.assertEqual(q.runner.verify(case,101,log),"rdp_ops-"+name)
                with self.assertRaises(ValueError):
                    q.runner.verify(case,101,log.replace(name,"wrong"))
        self.assertEqual(prior,(q.runner.TREE,q.runner.FAULTS))

    def test_empty_age_projection(self):
        # Analyze every valid depth and age under zero, one and two attempted
        # admissions. This projection does not run the guest or the prover.
        seen = set()
        for depth in range(27):
            for age in range(42 if depth else 1):
                for count in range(3):
                    retired = int(depth>0 and age==41)
                    admitted = count if depth+count<=26 else 0
                    after = (depth-retired+admitted, (age+int(depth>0))%42)
                    self.assertLessEqual(after[0],26)
                    self.assertLess(after[1],42)
                    if not after[0]:
                        self.assertEqual(after[1],0)
                        seen.add((depth,age))
        self.assertEqual(seen,{(0,0),(1,41)})
