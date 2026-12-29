"""Check discarded-primer boundaries separately from warm guest results."""
from copy import deepcopy
import unittest

from sp_detail_check import PLAN,PIN,RESULT,KEYS,old,score,validate


class PrimerDetail(unittest.TestCase):
    def test_controls(self):
        plan = old.read(PLAN,PIN)
        self.assertEqual(len(plan["controls"]),216)
        deltas = [n-r["warm"]["primer"] for r,n in zip(plan["controls"],plan["primer_steps"],strict=True)]
        self.assertNotIn(0,deltas)
        self.assertEqual((min(deltas),max(deltas)),(-301,609))

    def test_markers(self):
        pair = old.read(PLAN,PIN)["controls"][0]
        for path in ("end","cold","warm"):
            bad = deepcopy(pair)
            if path=="end":
                bad["end"][2]+=1
            elif path=="cold":
                bad["cold"]["call"][0]+=4
            else:
                bad["warm"]["bits"]="1"*120
            with self.assertRaises(ValueError):
                validate(bad,KEYS[0])

    def test_held(self):
        observed = score(old.read(RESULT))
        self.assertEqual(observed["range"],[-301,609])
        changes = observed["differences"]
        self.assertEqual([changes[k] for k in ("reference","count_deltas","clock_deltas")],[206,107,14])
        self.assertFalse(any(changes[k] for k in ("wrong_steps","different_change_sets","bits","issue","origin_failure")))

    def test_primer_mismatch(self):
        records = old.read(RESULT)
        records[0]["cold"]["trace"]="0"*64
        with self.assertRaisesRegex(ValueError,"observer or cold changed"):
            score(records)


if __name__=="__main__":
    unittest.main()
