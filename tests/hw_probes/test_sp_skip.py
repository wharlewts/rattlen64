"""Check deadlines, branch destinations and the held phase-6 discriminator."""
from copy import deepcopy
import unittest

from sp_skip import PLAN,SKIPS,RESULT,fragment
from sp_skip_check import old,PIN,score


class Skip(unittest.TestCase):
    def test_branch(self):
        self.assertEqual(fragment(-1),bytes(16))
        for n in SKIPS[1:]:
            insn = int.from_bytes(fragment(n)[:4],"big")
            self.assertEqual(insn>>16,0x1000)
            self.assertEqual(0x176c+4+(insn&65535)*4,0x1774+4*n)
            self.assertEqual(fragment(n)[4:],bytes(12))
        with self.assertRaises(ValueError):
            fragment(3)

    def test_targets(self):
        plan = old.read(PLAN,PIN)
        self.assertEqual(len(set(sum(plan["images"],[]))),288)
        for n,overlap,wait in zip(SKIPS,("111","111","101","010"),("111","111","000","111"),strict=True):
            for policy,string in (("overlap",overlap),("wait",wait)):
                bits = plan["targets"][f"{policy}/{n}"]["bits"]
                self.assertEqual(bits["18-2"],list(map(int,string)))
                for gap in (17,18,19):
                    self.assertEqual([1-q for q in bits[f"{gap}-2"]],bits[f"{gap}-3"])

    def test_controls(self):
        report = old.read(RESULT)
        result = score(report)
        self.assertEqual(result["policy_differences"][-1]["first"],0)
        self.assertEqual(result["checks"]["abstain"],5)
        self.assertFalse(any(v for k,v in result["checks"].items() if k!="abstain"))
        self.assertEqual({tuple(r[-2:]) for r in result["unknown"]},{((37,29,30),(72,16))})
        for n in (1,2):
            self.assertEqual(result["policy_differences"][n]["changed_vectors"],36)
            self.assertEqual(result["policy_differences"][n]["gap18"],8)
        bad = deepcopy(report)
        bad["results"]["wait/2"][0]["trace"]="0"*64
        with self.assertRaises(ValueError):
            score(bad)
