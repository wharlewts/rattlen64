"""Verify paired-read control integrity and the service/read tie."""
import unittest

import aipair as pair


class Pair(unittest.TestCase):
    def setUp(self):
        self.doc = pair.read(pair.ARCHIVE)

    def test_full_panel(self):
        self.assertEqual(pair.digest(pair.ARCHIVE.read_bytes()),
                         'c4236cf864f22f7d96498595ace4258073b2d5905ce533dde957ae5e9c62124c')
        verdict = pair.score(self.doc)
        self.assertEqual(verdict['baselines'],48)
        self.assertEqual(verdict['changed_trigger_clocks'],{'original':262,'sham':192})
        self.assertEqual(verdict['historical_unresolved'],10)
        self.assertEqual(verdict['second_len_by_mode'],
                         {m:([32,0] if m<=29 else [0,32]) for m in pair.MODES})

    def test_exact_edge(self):
        state = [1,1519,2,256,16,0,37,1545,0,0]
        self.assertEqual(pair.live(state,66,29)[3],248)
        self.assertEqual(pair.live(state,66,30)[3],256)
        self.assertEqual(pair.live(state,67,30)[3],248)
        self.assertEqual(pair.live(state,67,31)[3],256)

    def test_assembly(self):
        edits = pair.edits('long','paired')
        self.assertEqual(edits[0],(0x82c,0x8d2e0008,(35<<26)|(8<<21)|(14<<16)|4))
        self.assertEqual(edits[1],(0x834,0x31ce0004,(14<<16)|(14<<11)|(12<<6)))
        self.assertEqual(pair.edits('long','sham'),edits[:1])
        self.assertEqual(pair.edits('long','original'),[])
        with self.assertRaisesRegex(ValueError,'guest template'):
            pair.source('moved','long','paired')

    def test_bad_second_read(self):
        self.doc['edits'][3][-2] = 0
        with self.assertRaisesRegex(ValueError,'second prediction'):
            pair.score(self.doc)

    def test_changed_primer(self):
        self.doc['edits'][0][0][0] += 1
        with self.assertRaisesRegex(ValueError,'primer'):
            pair.score(self.doc)

    def test_changing_another_record(self):
        self.doc['base'][2][3] = '0'*64
        with self.assertRaisesRegex(ValueError,'other guest records'):
            pair.score(self.doc)

    def test_short_hold(self):
        self.doc['base'][5][4][10][5] = 8
        with self.assertRaisesRegex(ValueError,'hold'):
            pair.score(self.doc)


if __name__ == '__main__':
    unittest.main()
