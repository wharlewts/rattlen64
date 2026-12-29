"""Guard the held SP assertion comparisons and schedule boundaries."""
from copy import deepcopy
import unittest

from sp_polarity import HELD,dispatch,jobs,old,schedule
from sp_polarity_plan import bit
from sp_polarity_check import score,verify_plan


class Polarity(unittest.TestCase):
    def test_fixed_pc(self):
        ack = bytes.fromhex("340f0556 34180010 25030010 340e0008 0c000300 24b0010c")
        assertion = bytes.fromhex("340f0556 34180008 25030010 340e0010 0c000300 24b0010c")
        self.assertEqual(dispatch(18,2),ack)
        self.assertEqual(dispatch(18,3),assertion)
        for gap in (17,18,19):
            a,b = schedule(gap,2),schedule(gap,3)
            self.assertEqual([i for i in range(120) if a[i]!=b[i]],[0,40,80])
            self.assertEqual(int.from_bytes(dispatch(gap,3)[-2:],"big"),340-4*gap)
        with self.assertRaises(ValueError):
            dispatch(20,3)

    def test_boundaries(self):
        for residue in (0,3,6):
            self.assertEqual([bit(residue,g,2) for g in (17,18,19)],[1,int(residue!=3),0])
            self.assertEqual([bit(residue,g,3) for g in (17,18,19)],[0,int(residue==3),1])
        self.assertEqual((len(jobs(True)),len(jobs(False))),(36,432))

    def test_plan(self):
        plan = verify_plan()
        self.assertEqual(plan["groups"],{"100":["overlap-0"],"111":["overlap-3","overlap-6","wait-6"],
                                         "011":["wait-0"],"110":["wait-3"]})

    def test_receipt(self):
        receipt = old.read(HELD)
        result = score(receipt)
        self.assertEqual(result["paired"],{17:36,18:36,19:36})
        self.assertFalse(result["errors"])
        self.assertEqual(result["reference_differences"]["words"],105)
        self.assertEqual(result["identical_policy_bits"],{6:36})
        self.assertEqual(result["transfer"]["bit-18-40"],20)
        bad = deepcopy(receipt)
        bad["runs"][0]["trace"] = "0"*64
        with self.assertRaises(ValueError):
            score(bad)
        bad = deepcopy(receipt)
        bad["runs"][0]["bits"] = "1"*120
        with self.assertRaises(ValueError):
            score(bad)


if __name__=="__main__":
    unittest.main()
