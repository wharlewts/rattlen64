"""Regression controls for the first-beat calendar and timing scope."""
import unittest
import aiservice as a


def direct(clock, edge, refresh, video, origin):
    """Explicitly round the most recent request for each of the 11 slots."""
    for j, offset in enumerate(a.SLOTS):
        raw = clock - ((clock-origin-offset) % a.LINE)
        start = raw + (edge-raw) % a.M
        end = start + a.M*(video + (54*refresh if j == 0 else 0))
        if start <= clock < end:
            return (end-clock + a.P-1)//a.P
    return 0


class Service(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = a.read(a.ARCHIVE)
        cls.result = a.score(cls.rows)
        cls.end = a.score(cls.rows,0)

    def test_direct(self):
        # Include line wrap, exact beat/start coincidence and bus release.
        for clock, edge, refresh, video in ((25,1,1,16),(35000,8,0,11),(12345,4,1,0)):
            waits = [direct(clock,edge,refresh,video,p) for p in range(a.LINE)]
            for d in (1,7,8,9,54,58,105,106):
                exact = sum(1 << i for i,w in enumerate(waits) if w >= d)
                self.assertTrue(exact == a.mask(clock,edge,refresh,video,d))

    def test_archive(self):
        self.assertEqual(a.digest(a.ARCHIVE.read_bytes()),
                         'd95b2dfc364ee186e3a5f32c9a2538c2bb137cbfa736308e146b3046d89de80c')
        self.assertEqual(sum(map(len,self.rows.values())),192)
        self.assertEqual(self.result['unresolved'],10)
        for answer in (self.result,self.end):
            for job,rec in answer['jobs'].items():
                self.assertEqual(len(rec['limits']),2 if 'zero' in job else 15)
                for _,first,late in rec['limits']:
                    self.assertTrue(first <= 9 < late)
                for n,cap in rec['captures'].items():
                    self.assertEqual((n % 2 == 0), 'silent' in job)
                    if len(cap['changed']) < 2:
                        self.assertGreater(cap['counts']['1/0'][1],0)
                    elif 'paused' in job or 'wait' in job:
                        self.assertTrue(all(x == [0,0] for x in cap['counts'].values()))

    def test_next_status(self):
        key = 'overlap-obs-zero-next_zero-pipeline'
        counts = self.result['jobs'][key]['captures'][5]['counts']
        self.assertEqual(counts['1/11'],[567,0])
        self.assertEqual(counts['1/16'],[972,0])
        self.assertEqual(counts['0/16'],[324,324])
        self.assertEqual(counts['1/either'],[972,270])
        final = self.end['jobs'][key]['captures'][5]['counts']
        self.assertEqual(final['1/16'],[918,0])
        self.assertEqual(final['1/either'],[918,270])

    def test_single_zero(self):
        for key,d in self.result['jobs'].items():
            if 'zero' in key:
                inputs = {c:(clock+37)*6 for c,clock,*_ in self.rows[key]}
                windows = [(c,inputs[c],f,l) for c,f,l in d['limits']]
                for case in (2259,2260):
                    self.assertGreater(a.compatible(windows,[case],1,0,True),0)

    def test_sample_edge(self):
        key = 'wait-obs-zero-next_zero-silent-pipeline'
        # The delayed first beat can miss a DAC edge even with same next STATUS.
        self.assertEqual(self.result['jobs'][key]['limits'][0],[2259,7,54])
        with self.assertRaisesRegex(ValueError,'job grid'):
            a.score({})


if __name__ == '__main__':
    unittest.main()
