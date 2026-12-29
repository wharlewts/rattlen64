"""Verify interleaved STATUS/LEN controls and early-sample vs late-beat separation."""
import unittest

import aiinter as inter


class Interleave(unittest.TestCase):
    def setUp(self):
        self.doc = inter.read(inter.ARCHIVE)

    def test_full_panel(self):
        self.assertEqual(inter.digest(inter.ARCHIVE.read_bytes()),
                         'bf0a03f79c50c973695174d83c28933a8d21a110f0c6140b2f4be6912a5adde9')
        verdict = inter.score(self.doc)
        self.assertEqual(verdict['baselines'], 32)
        self.assertEqual(verdict['edits'], 384)
        self.assertEqual(verdict['historical_unresolved'], 10)
        out = verdict['outcomes']
        # 2404: sll ties mode 1 with delays 8 and 9; lsl separates idle (1,7) from BUSY (8,9).
        for size in inter.SIZES:
            self.assertEqual(out[f'{size}-sll-2404']['1'][0], out[f'{size}-sll-2404']['8'][0])
            self.assertEqual(out[f'{size}-sll-2404']['1'][0], out[f'{size}-sll-2404']['9'][0])
            self.assertEqual(out[f'{size}-lsl-2404']['1'][0] & inter.MASK, 0)
            self.assertEqual(out[f'{size}-lsl-2404']['7'][0] & inter.MASK, 0)
            self.assertEqual(out[f'{size}-lsl-2404']['8'][0] & inter.MASK, 0x40000000)
            self.assertEqual(out[f'{size}-lsl-2404']['9'][0] & inter.MASK, 0x40000000)
        # 2416 with 8-byte prime: sll guest word is identical across all four modes,
        # while lsl separates BUSY (1,7) from FULL (8,9), and middle IRQ splits 8 vs 9.
        self.assertEqual(len({out['8-sll-2416'][str(m)][0] for m in inter.MODES}), 1)
        self.assertEqual(out['8-lsl-2416']['1'][0] & inter.MASK, 0x40000000)
        self.assertEqual(out['8-lsl-2416']['7'][0] & inter.MASK, 0x40000000)
        self.assertEqual(out['8-lsl-2416']['8'][0] & inter.MASK, inter.MASK)
        self.assertEqual(out['8-lsl-2416']['9'][0] & inter.MASK, inter.MASK)
        self.assertEqual((out['8-lsl-2416']['8'][1], out['8-lsl-2416']['9'][1]), (4, 0))
        # 256-byte prime keeps STATUS FULL across both orders at 2411 and 2416.
        for order in inter.ORDERS:
            for target in (2411, 2416):
                for m in inter.MODES:
                    self.assertEqual(out[f'256-{order}-{target}'][str(m)][0] & inter.MASK, inter.MASK)

    def test_exact_boundary(self):
        start = [1, 1519, 2, 8, 8, 0, 37, 656, 0, 0]
        self.assertEqual(inter.predict(start, (22, 45, 67), 'lsl', 1), (0x40008040, 4))
        self.assertEqual(inter.predict(start, (22, 45, 67), 'lsl', 7), (0x40008040, 4))
        self.assertEqual(inter.predict(start, (22, 45, 67), 'lsl', 8), (0xc0008041, 4))
        self.assertEqual(inter.predict(start, (22, 45, 67), 'lsl', 9), (0xc0008041, 0))

    def test_source_validation(self):
        with self.assertRaisesRegex(ValueError, 'unknown guest'):
            inter.source('', '16', 'sll')
        with self.assertRaisesRegex(ValueError, 'guest template'):
            inter.source('moved', '8', 'lsl')

    def test_negative_controls(self):
        bad = inter.read(inter.ARCHIVE)
        bad['edits'][0][3] ^= 1
        with self.assertRaisesRegex(ValueError, 'edit prediction'):
            inter.score(bad)
        bad = inter.read(inter.ARCHIVE)
        bad['edits'][0][4] ^= 4
        with self.assertRaisesRegex(ValueError, 'edit prediction'):
            inter.score(bad)
        bad = inter.read(inter.ARCHIVE)
        bad['edits'][0][0][0] += 1
        with self.assertRaisesRegex(ValueError, 'primer'):
            inter.score(bad)


if __name__ == '__main__':
    unittest.main()
