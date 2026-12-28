"""Offline mutation checks for the masked Count controls."""
import io
import shutil
import struct
import unittest

import restore_fill as fill
import restore_transfer as transfer
import restore_transition as transition


class FillTests(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(fill.inventory()), 22)
        self.assertFalse(fill.GRID.keys() & fill.HOLDOUT.keys())
        with self.assertRaises(ValueError):
            fill.fill_words(fill.Fill('gap8', 0xf00, 0xea0))

    def test_capture_set(self):
        hdr = 'layout,repeat,rom_sha256,before2011,cause2011,before,cause\n'
        sha = fill.inventory()['g8-none']['rom_sha256']
        line = 'g8-none,{},'+sha+',fffffffe,00000000,fffffffe,00000000\n'
        valid = hdr + ''.join(line.format(i) for i in range(1, 4))

        def score(csv):
            return [r['match'] for r in fill.score_set(io.StringIO(csv), ['g8-none'])]

        self.assertEqual(score(valid), [True]*3)
        self.assertEqual(score(valid.replace('00000000', '00008000', 1)), [False, True, True])
        self.assertEqual(score(valid.replace('fffffffe', 'ffffffff', 1)), [False, True, True])
        for data in (hdr, valid + line.format(1), valid.replace(sha, '0'*64),
                     valid.replace('fffffffe', 'f')):
            with self.assertRaises(ValueError):
                score(data)

    def test_dpc(self):
        self.assertEqual(fill.classify(15, 15), 'both')
        self.assertEqual(fill.classify(15, -3), 'outer')
        self.assertEqual(fill.classify(-3, 3), 'none')
        for pair in ((14, 14), (15, 4), (-15, -15)):
            self.assertEqual(fill.classify(*pair), 'outside')
        row = dict(before2011='ff00001a', cause2011='ff000010', before='00000008', cause='00000001')
        meta = fill.inventory()['d74-none']
        self.assertTrue(fill.score(row, meta)['match'])
        with self.assertRaises(ValueError):
            fill.score(dict(row, cause='00000009'), meta)


class TransferTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('mips-linux-gnu-as') and shutil.which('mips-linux-gnu-objcopy'),
                         'requires MIPS binutils')
    def test_assembly(self):
        for layout in fill.LAYOUTS.values():
            self.assertEqual(len(fill.assemble(layout)), 92)
        for layout in transfer.LAYOUTS.values():
            words = struct.unpack('>23I', transfer.assemble(layout))
            self.assertEqual(words[8+layout.gap], 0x40aa4800 if layout.double else 0x408a4800)
            if layout.bd:
                self.assertEqual(words[7+layout.gap], 0x10000002)
                self.assertEqual(words[9+layout.gap], 0x340f0055)

    def test_width(self):
        rows = transfer.inventory()
        self.assertEqual(len(transfer.HARDWARE), 10)
        for name, layout in transfer.LAYOUTS.items():
            self.assertEqual(bool(layout.double), name in transfer.SOFTWARE)
            old, new = (rows[name, model] for model in ('original', 'sample'))
            differs = name in ('mt9', 'bd9', 'dmt9', 'adjacent', 'ackminus2')
            self.assertEqual(old['cause'] != new['cause'], differs)
            self.assertEqual(new['epc1'], new['epc2'])
            self.assertEqual(new['compare'], '00000000')

    def test_gated(self):
        report = ('mt=0 dmt=28 relatch=true inhibit=true clear=true branch=true '
                  'dbranch=false irq=true fault=true other=true\n')
        transition.check('gated', report)
        for altered in (report.replace('false', 'true'), report.replace('28', '0'),
                        report.replace('true', 'false', 1), report + report):
            with self.assertRaises(ValueError):
                transition.check('gated', altered)
        with self.assertRaises(ValueError):
            transition.validate_trace('gated', '0\n'*864 + report)


if __name__ == '__main__':
    unittest.main()
