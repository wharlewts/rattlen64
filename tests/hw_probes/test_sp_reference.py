"""Keep out-of-domain signatures separate from their mechanical explanation."""
from copy import deepcopy
import unittest

from sp_reference_check import REPORT,old,replay,score


class Reference(unittest.TestCase):
    def test_fold(self):
        result = score(old.read(REPORT))
        self.assertEqual(result["abstention [0, 99, 0, 0]"],5)
        self.assertEqual(sum(result.values()),20)

    def test_boundary(self):
        seed = [3,10462,3,0]
        on = replay(seed,True)
        off = replay(seed,False)
        self.assertEqual(on[3],((37,29,30),(72,16)))
        self.assertEqual(off[3],((29,28,30),(60,16)))
        self.assertEqual([on[0][i]-off[0][i] for i in (7,11,14,19)],[0,17,1,0])

    def test_reject(self):
        source = old.read(REPORT)
        for field,i in (("durations",11),("seed",3),("slots",1)):
            bad = deepcopy(source)
            bad["rows"][0][field][i]+=1
            with self.assertRaises(ValueError):
                score(bad)
