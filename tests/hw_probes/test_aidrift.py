"""Use direct shifts of all absolute clocks to check phase-set rotations."""
import unittest

import aidrift as d


class Drift(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = d.read(d.ARCHIVE)
        cls.records = d.read(d.svc.ARCHIVE)
        cls.score = {'sample': d.svc.score(cls.records)}

    def test_archive(self):
        self.assertEqual(d.digest(d.ARCHIVE.read_bytes()),
                         'cf4efbcef1c8aea819d6dd4c655d5c217676287bc2c4155515495a8e7f099f33')
        for lane,first,ppm in [('overlap',54,59),('wait',50,55)]:
            entries = self.results[lane+'-sample']
            self.assertEqual(len(entries),16)
            primary = entries['1/either/1']
            self.assertEqual([x[0] for x in primary['step'][1]],[first]*7)
            self.assertEqual(primary['ppm'][1][0],ppm)
            for name,entry in entries.items():
                if name.endswith('/1'):
                    self.assertTrue(all(x is None or abs(x[0]) >= first
                                        for y in entry['step'] for x in y))
                    self.assertTrue(all(x is None or abs(x[0]) >= ppm for x in entry['ppm']))

    def test_direct(self):
        for lane in ('overlap','wait'):
            rows = d.inputs(lane,'sample',self.records,self.score)
            for v in (16,'either'):
                entry = self.results[lane+'-sample'][f'1/{v}/1']
                for i,sign in enumerate((-1,1)):
                    for cut,(amount,expected) in zip(d.CUTS,entry['step'][i]):
                        for offset,total in ((amount,expected),(amount-sign,0)):
                            shifted = [(c,t+d.P*offset*(c>cut),a,b) for c,t,a,b in rows]
                            self.assertEqual(d.svc.compatible(shifted,d.PAIR,1,v,True),total)
                    rate,count = entry['ppm'][i]
                    for off,total in ((rate,count),(rate-sign,0)):
                        shifted = [(c,t+d.P*d.shift((t-rows[0][1])//d.P,off),a,b)
                                   for c,t,a,b in rows]
                        self.assertEqual(d.svc.compatible(shifted,d.PAIR,1,v,True),total)

    def test_rounding(self):
        self.assertEqual([d.shift(500000,k) for k in (1,2,-1,-2)],[1,1,-1,-1])
        self.assertEqual(d.shift(499999,1),0)

    def test_wrap(self):
        for ticks in [-d.LINE,0,d.LINE,3*d.LINE]:
            self.assertEqual(d.displaced(37,ticks),37)
        self.assertEqual(d.displaced(1,-1),1 << (d.LINE-1))


if __name__ == '__main__':
    unittest.main()
