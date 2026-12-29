"""Contract hygiene and refusal classifier for the optional queue proof."""
import unittest
import dp_queue as q


class Queue(unittest.TestCase):
    def test_only_contract_changes(self):
        patch = (q.HERE/"dp_queue.patch").read_text()
        paths = [s for s in patch.splitlines() if s.startswith("+++ ")]
        self.assertEqual(paths,["+++ b/crates/n64/src/lib.rt","+++ b/crates/n64/src/rdp_ops.rt",
                                "+++ b/crates/n64/proofs/Invariants.antt"])
        patch,loops = patch.split("--- a/crates/n64/proofs/Invariants.antt")
        for field in ("dp_depth","dp_age","dp_bits"):
            self.assertEqual(loops.count(f"now.n64.old.{field} ≡ now.args.n64.old.{field}"),4)
        for hunk in patch.split("@@\n")[1:]:
            lines = hunk.split("\n@@")[0].splitlines()
            old = "\n".join(s[1:] for s in lines if s.startswith("-") and not s.startswith("---"))
            new = "\n".join(s[1:] for s in lines if s.startswith("+") and not s.startswith("+++"))
            self.assertEqual(q.executable(old),q.executable(new+"\n"))
        self.assertIn("new.dp_depth ≤ 26",patch)
        self.assertIn("(bit_or n64.old.bus.mi.intr 32) % 64",patch)

    def test_control_targets(self):
        before = q.runner.TREE,q.runner.FAULTS
        with q.configured():
            for mutant,(name,broken,replacement) in q.FAULTS.items():
                self.assertEqual(q.runner.mutate(broken,mutant),replacement)
                with self.assertRaises(ValueError):
                    q.runner.mutate(broken+broken,mutant)
                output = (f"error: `rdp_ops-{name}` has goals that its tactic doesn't prove\n"
                          "  goal 1, line 31\n"
                          "error: the theorem of `rattlen64_n64` failed, so nothing is proved\n")
                self.assertEqual(q.runner.verify(mutant,101,output),"rdp_ops-"+name)
                for code,text in [(0,output),(101,output.replace(name,"wrong")),
                                  (101,output+"stopped at its own limit")]:
                    with self.assertRaises(ValueError):
                        q.runner.verify(mutant,code,text)
        self.assertEqual(before,(q.runner.TREE,q.runner.FAULTS))

    def test_capacity_projection(self):
        # Concrete witnesses for the arithmetic behind two targeted edits.
        # This does not execute the Rust or replace the symbolic check.
        faults,early = set(),set()
        for depth in range(27):
            for age in range(42):
                for batch in (1,2):
                    remain = depth-int(depth>0 and age==41)
                    correct = remain+(depth+batch<=26)*batch
                    self.assertLessEqual(correct,26)
                    if remain+batch>26:
                        faults.add((depth,batch))
                    if depth==26 and remain+batch<=26:
                        early.add((age,batch))
                        self.assertEqual(correct,25)
        self.assertEqual(faults,{(26,1),(25,2),(26,2)})
        self.assertEqual(early,{(41,1)})

    def test_head_projection(self):
        # Queue bits use least-significant-first order.
        for length in range(1,7):
            for word in range(1<<length):
                queue = [int(c) for c in reversed(f"{word:0{length}b}")]
                self.assertEqual(queue[0],int(bool(word&1)))
                self.assertEqual(word>>1,sum(b<<i for i,b in enumerate(queue[1:])))
                for pending in range(64):
                    expected = pending|32 if queue[0] else pending
                    self.assertEqual(expected&31,pending&31)
                    self.assertEqual(bool(expected&32),bool(queue[0] or pending&32))
