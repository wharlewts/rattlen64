import unittest

import cop1_capture as c


class BoundaryCapture(unittest.TestCase):
    def test_result_width(self):
        row = [(0, 0), (0x80000000, 0), (0x01001004, 0), (0, c.SITE)]
        cvt = list(c.extract('cvtwd', row * 32))
        self.assertEqual(cvt[0], ['80000000', '0', '01001004', '00000000', '00000000'])
        row[3] = (0, 0)
        mul = list(c.extract('mulraw', row * 32))
        self.assertEqual(mul[0][0], '8000000000000000')

    def test_recovery(self):
        row = [(0, 0), (0xdeadbeef, 1), (0x01020003, 60), (c.SITE, c.SITE)]
        self.assertEqual(list(c.extract('cvtwd', row * 32))[0][1], '1')
        for index, changed in [(0, (0, 1)), (1, (0, 2)), (3, (c.SITE+4, c.SITE)),
                               (3, (c.SITE, c.SITE+4))]:
            bad = row.copy()
            bad[index] = changed
            with self.assertRaises(ValueError):
                list(c.extract('cvtwd', bad * 32))
        with self.assertRaises(ValueError):
            list(c.extract('cvtwd', row * 31))
