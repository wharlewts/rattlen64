import json
import unittest
import inventory as inv
import replay
from verify_panel import metrics


class Architecture(unittest.TestCase):
    def test_frozen_draft(self):
        raw = (inv.HERE / 'draft.json').read_text()
        inv.validate(json.loads(raw, object_pairs_hook=inv.vi.unique_keys))
        with self.assertRaises(ValueError):
            json.loads('{"id":"a","id":"b"}', object_pairs_hook=inv.vi.unique_keys)

    def test_negative_drafts(self):
        mutations = [lambda rows: rows.pop(), lambda rows: rows.append(rows[0]),
                     lambda rows: rows[1].update(id=rows[0]['id']),
                     lambda rows: rows[0].update(domain='VI'),
                     lambda rows: rows[0].update(entry=''),
                     lambda rows: rows[0].update(revision='obsolete'),
                     lambda rows: rows[0]['evidence'].update(silicon='pass')]
        for mutate in mutations:
            doc = inv.manifest()
            mutate(doc['requirements'])
            with self.assertRaises(ValueError):
                inv.validate(doc)

    def test_ranking(self):
        a = {'x': 'pass', 'y': 'pass'}
        b = {'x': 'fail', 'y': 'pass'}
        self.assertEqual(inv.compare(a,b), 'strict')
        self.assertEqual(inv.compare(b,a), 'counterexample')
        self.assertEqual(inv.compare(a,a), 'tie')
        self.assertEqual(inv.compare(a, dict(b,y='unknown')), 'inconclusive')
        for bad in ({}, {'x':'pass'}, dict(b,x='absent')):
            with self.assertRaises(ValueError):
                inv.compare(a,bad)

    def test_video(self):
        frozen = json.loads((inv.HERE / 'video.json').read_text())
        self.assertEqual(inv.video(), frozen)
        self.assertEqual(sum(x['fields'] for x in frozen['vi']), 664)
        self.assertEqual(sum(x['native'] for x in frozen['vi']), 21)
        ordinary, analytic = 'aa-none-rgba5551', 'per-scanline-xh'
        for name, size in [(ordinary,1), (ordinary,33), (analytic,1)]:
            inv.vi.check_request(name,size)
        for name, size in [(ordinary,34), (ordinary,0), (analytic,33), ('bogus',1)]:
            with self.assertRaises(ValueError):
                inv.vi.check_request(name,size)

    def test_black_agreement_is_separate(self):
        fields = [dict(pixels=p, nonblack_pixels=c, dual_nonempty_raw_equal=raw,
                       alpha_differences=alpha) for p,c,raw,alpha in
                  [(0,0,False,0), (1,0,True,0), (1,1,False,1)]]
        self.assertEqual(metrics(fields), dict(fields=3, empty=1, nonempty_black=1,
                                               nonblack=1, dual_raw=1,
                                               dual_raw_nonblack=0, alpha_differences=1))

    def test_trace(self):
        trace = inv.HERE.parents[1] / '_bmad-output/architecture-proof/evidence/guest.txt'
        rows = trace.read_text().splitlines()
        self.assertEqual(replay.declarations(rows).count(' : Rel '), 12)
        with self.assertRaises(ValueError):
            replay.declarations(rows[:-1])
        for i in range(3,30):
            fields = rows[10].split()
            fields[i] = '98765'
            with self.assertRaises(ValueError):
                replay.declarations(rows[:10] + [' '.join(fields)] + rows[11:])


if __name__ == '__main__':
    unittest.main()
