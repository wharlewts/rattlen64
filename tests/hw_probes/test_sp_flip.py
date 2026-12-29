"""Reject invalid command interventions and verify the frozen split."""
from copy import deepcopy
import unittest

from sp_flip_check import KEYS,PLAN,PIN,RESULT,old,score,verify


class Flip(unittest.TestCase):
    def test_plan(self):
        plan = old.read(PLAN,PIN)
        self.assertEqual(len(plan["targets"]),216)
        for key,(issue,a,b) in zip(KEYS,plan["targets"],strict=True):
            self.assertIn(issue,(0,3,6))
            self.assertEqual(a+b,1)
            if key[3]==18:
                self.assertEqual(a==key[4]%2,issue==3)

    def test_receipt(self):
        report = score(old.read(RESULT))
        self.assertEqual(report["misses"],{"steps":216})
        self.assertEqual(report["step_range"],[-339,407])
        self.assertFalse(any(report["posthoc"].values()))

    def test_gates(self):
        pair = old.read(RESULT)["pairs"][0]
        for j in (2,4,5):
            mutant = deepcopy(pair)
            mutant[1]["marker"][j]+=1
            with self.assertRaises(ValueError):
                verify(mutant,KEYS[0])
        bad = deepcopy(pair)
        bad[1]["bits"] = bad[0]["bits"]
        with self.assertRaises(ValueError):
            verify(bad,KEYS[0])


if __name__=="__main__":
    unittest.main()
