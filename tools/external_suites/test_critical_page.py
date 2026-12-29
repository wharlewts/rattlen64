"""Independent address, program and inventory checks for the prime sweep."""
from collections import Counter
from hashlib import sha256
import shutil
import unittest

import critical_bank as cb
import critical_page as cg
import critical_pair as cq


class PageBuilder(unittest.TestCase):
    def test_addresses(self):
        groups = Counter(x.group for x in cg.LAYOUTS.values())
        self.assertEqual(groups, dict(calibration=18, held=20, control=2))
        self.assertEqual(list(cg.LAYOUTS)[-2:], ['cg-a0-pad', 'cg-a0-x13pad'])
        for kind, target, bits in [('a', 0x200c40, range(13, 21)),
                                   ('b', 0x600d40, (*range(13, 21), 22))]:
            for bit in (None, *bits):
                for off in (0, 8):
                    state = 'hot' if bit is None else f'x{bit}'
                    x = cg.LAYOUTS[f'cg-{kind}{off}-{state}']
                    prime = target if bit is None else target ^ (1 << bit)
                    self.assertEqual((x.bit, x.offset, x.pad), (bit, off, 0))
                    code = cg.expected(x)
                    cg.guard(x, code)
                    loads = [pa for _, op, pa in cg.decode(code) if op == 35]
                    self.assertEqual(loads, [prime, target+off, target+8-off])
                    self.assertEqual((prime >> 4) & 511, 196 if kind == 'a' else 212)

    def test_bank_and_pad_controls(self):
        for state, old in [('hot', 'hot'), ('x13', 'same')]:
            for offset in (0, 8):
                x = cg.LAYOUTS[f'cg-a{offset}-{state}']
                self.assertEqual(cg.expected(x), cb.expected(cb.LAYOUTS[f'cb-a{offset}-{old}']))
        for state, base, pair in [('pad', 'hot', 'hot'), ('x13pad', 'x13', 'miss')]:
            x = cg.LAYOUTS['cg-a0-'+state]
            before = cg.expected(cg.LAYOUTS['cg-a0-'+base])
            after = cg.expected(x)
            self.assertEqual(after[:192], before[:192])
            self.assertEqual(after[208:], before[208:])
            self.assertEqual(after[160:], cq.expected(cq.LAYOUTS['cq-p0-'+pair])[160:])

    @unittest.skipUnless(shutil.which('mips-linux-gnu-as') and shutil.which('mips-linux-gnu-objcopy'),
                         'requires MIPS binutils')
    def test_assembly(self):
        self.assertEqual(len({cg.assemble(x) for x in cg.LAYOUTS.values()}), 40)

    def test_reject_bad_programs(self):
        for x in [cg.Phase('b', 0, 21), cg.Phase('a', 8, 22), cg.Phase('a', 8, None, 1)]:
            with self.assertRaises(ValueError):
                x.parameters()
        x = cg.LAYOUTS['cg-b8-x15']
        code = cg.expected(x)
        self.assertEqual(code[128:136].hex(), '3c0d80618dad8d40')
        for i in range(120):
            bad = bytearray(code)
            bad[4*i+3] ^= 1
            with self.assertRaises(ValueError):
                cg.guard(x, bad)
        for lui in (0x3c0d8000, 0x3c0d8040, 0x3c0d8080, 0x3c0da061):
            with self.assertRaises(ValueError):
                cg.decode(code[:128] + lui.to_bytes(4, 'big') + code[132:])

    def test_inventory(self):
        rows = []
        for i, (name, x) in enumerate(cg.LAYOUTS.items()):
            row = dict(layout=name, words_sha256=sha256(cg.expected(x)).hexdigest(),
                       rom_sha256=f'{2*i:064x}', silent_sha256=f'{2*i+1:064x}', mark='1', extra='1')
            for key in ('group', 'kind', 'offset', 'state', 'pad'):
                row[key] = str(getattr(x, key))
            for key in ('prime_pa', 'request_pa', 'other_pa'):
                row[key] = f'{getattr(x, key):08x}'
            rows.append(row)
        self.assertEqual(list(cg.validate(rows)), list(cg.LAYOUTS))
        for bad in (rows[:-1], rows[::-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                cg.validate(bad)
        for key in ('prime_pa', 'request_pa', 'other_pa', 'words_sha256', 'rom_sha256',
                    'silent_sha256', 'mark', 'extra', 'pad', 'state', 'group', 'offset'):
            with self.assertRaises(ValueError):
                cg.validate([dict(rows[0], **{key: rows[-1]['silent_sha256']})] + rows[1:])
