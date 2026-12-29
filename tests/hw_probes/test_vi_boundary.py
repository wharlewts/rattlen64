"""Check signed edges independently and guard against incomplete VI observations."""
from copy import deepcopy
import unittest

from vi_boundary import FORECAST,service,row,threshold
from vi_boundary_check import RESULT,verify,split


class Boundary(unittest.TestCase):
    def test_minimum(self):
        # Enumerate every active row edge by a change in consecutive scanlines.
        edges = [k*17875 for k in range(1,128)
                 if ((44+k)//2)*640//2048 != ((43+k)//2)*640//2048]
        self.assertEqual(edges,[threshold(i) for i in range(7,7+len(edges))])
        self.assertEqual([row(1078002-d) for d in (5502,5503,5504)],[16,15,15])
        self.assertEqual([row(351510+d) for d in (5989,5990,5991)],[9,10,10])

    def test_samples(self):
        with self.assertRaises(ValueError):
            split(b"VIROW 2048 2147486344 6\n")
        with self.assertRaises(ValueError):
            split(b"VIROW 2048 2147486344 6\n"*4096)

    def test_frozen(self):
        plan = service.loads.read(FORECAST)
        report = service.loads.read(RESULT)
        verify(plan,report)
        self.assertEqual(plan["minima"],[-5503,5990])
        self.assertEqual(len(plan["targets"]),12)
        changed = deepcopy(report)
        changed["observations"]["11-delay2926-0"][2]["observed"][0][8] += 1
        with self.assertRaisesRegex(ValueError,"phase wrap"):
            verify(plan,changed)


if __name__=="__main__":
    unittest.main()
