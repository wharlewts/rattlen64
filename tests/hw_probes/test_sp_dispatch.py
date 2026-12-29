"""Observer relocation, deadline boundaries and held SP dispatch checks."""
from copy import deepcopy
import unittest

import sp_dispatch as model
from sp_dispatch_check import PIN,RESULT,score


class Dispatch(unittest.TestCase):
    def test_deadline(self):
        # Repeat begins with ACK 18, assertion 18, ACK 16 and ACK 19.
        self.assertEqual(model.forecast(0,"0"*120)[:4],"1010")
        self.assertEqual(model.forecast(0,"3"*120)[:4],"0110")
        self.assertEqual(model.forecast(0,"6"*120)[:4],"1010")

    def test_layout(self):
        for n in (1,2):
            pos = model.POS
            tail = bytes(0x101000-pos-4*n-36)
            original = bytes(pos+4*n)+model.STORES+model.RETURN+tail
            moved = model.move(original,n)
            self.assertEqual(moved[pos:],model.STORES+bytes(4*n)+model.RETURN+tail)
            with self.assertRaises(ValueError):
                model.move(moved,n)

    def test_scope(self):
        plan = model.old.read(model.PLAN,PIN)
        self.assertEqual(len(set(sum(plan["images"].values(),[]))),80)
        for key,value in plan["table"].items():
            pad,p,s = key.split("-")
            zero = plan["table"][f"0-{p}-{s}"]
            self.assertEqual(value["issue"][4:],zero["issue"][4:])
            self.assertEqual(value["bits"][1:],zero["bits"][1:])

    def test_held(self):
        doc = model.old.read(RESULT)
        summaries = score(doc)
        for result in summaries.values():
            self.assertEqual(result["pairs"],24)
            self.assertFalse(result["wrong"])
            self.assertFalse(any(result["vs_original"].values()))
        self.assertEqual(sum(x["conservative"]["abstain"] for x in summaries.values()),46)
        self.assertEqual([sum(summaries[v]["shifted_sp"].values()) for v in model.VARIANTS],[0,26,14,26,14])
        self.assertEqual(summaries["after1"]["changes_vs_zero"]["bit-repeat-18-2-0-0"],2)
        self.assertEqual(summaries["after2"]["changes_vs_zero"]["bit-swap-18-2-0-0"],2)
        changed = deepcopy(doc)
        changed["results"]["after1"][0]["trace"] = "0"*64
        with self.assertRaises(ValueError):
            score(changed)


if __name__=="__main__":
    unittest.main()
