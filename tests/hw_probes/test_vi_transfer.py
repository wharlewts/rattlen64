"""Guard the left-window gate, new VI midpoints, and held service traces."""
from copy import deepcopy
from struct import unpack
import unittest

from check_vi_transfer import expected_gate
from test_vi_delay import walk
from vi_transfer import PLAN,service,geometry
from vi_transfer_check import RESULT,assess,verify
from vi_transfer_model import run,deadlines


class Transfer(unittest.TestCase):
    def test_gates(self):
        for case,target in ((2905,0x8e8),(2906,0x904),(2926,0x904)):
            insns = unpack(">31I",expected_gate(case))
            for caller in (0x8e8,0x904):
                for arm in range(5):
                    path,reads,_ = walk(insns,0x80000000+caller,1,arm)
                    self.assertEqual(len(path),28+arm%4 if caller == target else 4)
                    self.assertEqual(len(reads),2 if caller == target else 0)

    def test_geometry(self):
        self.assertEqual(deadlines(0x010c02ec),(8,list(service.OFFSETS)))
        self.assertEqual(deadlines(geometry(2905)),(5,[2958,21261,24219,27177,30135,33093]+[34572]*5+[0]))
        self.assertEqual(deadlines(geometry(2906)),(5,[2958,6471,9429,12387,15345,18303]+[19782]*5+[0]))
        self.assertEqual(deadlines(geometry(2926)),(8,[2958,6378,9151,11924,14698,17471,20244,
                                                       23017,25790,27177,27177,0]))

    def test_midpoint(self):
        targets = service.loads.read(PLAN)["targets"]
        for suffix,index in (("",10),("-silent",11)):
            for arm,row in enumerate(targets["00-delay2905"+suffix][:2]):
                seed = row["observed"][0]
                _,(a,b),_ = run(seed,geometry(2905))
                # Reconstruct the first-line measured arbitration in ticks.
                before = sum(sum(t) for t in a[:index]+b[:index])
                tick = seed[0]+index*(246+60+246+198)+before+246+60+sum(a[index])
                due = service.ceil9(seed[4]+33093)
                self.assertEqual(service.ceil9(tick)+54-due,0 if arm else -18)
                self.assertEqual(b[index],(0,99,0,3) if arm else (0,0,0,0))

    def test_panel(self):
        plan,panel = service.loads.read(PLAN),service.loads.read(RESULT)
        totals = verify(plan,panel)
        self.assertEqual(totals["00-delay2905"],[101999,102018,102017,102017,101999])
        name = "00-delay2906"
        for row in plan["targets"][name]:
            self.assertEqual(row["ties"],[[],[697,837,1211,1585,1959]])
        control,target = plan["controls"][name],plan["targets"][name][4]
        for field in ("before","full","entry","observed"):
            group = deepcopy(panel["observations"][name][-1])
            group[0][field] = None
            with self.assertRaises(ValueError):
                assess(group,control,target,4)


if __name__ == "__main__":
    unittest.main()
