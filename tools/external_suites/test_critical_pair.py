"""Controls for the paired endpoint experiment."""
import csv
import io
import shutil
import unittest

import critical_pair as cq
import critical_pair_score as score
from critical_phase_score import HEADER, WORDS


def fixture(effect=0, calibration=False):
    for (name, repeat), image in score.trials(calibration).items():
        x = cq.LAYOUTS[name]
        total = 20480 if x.kind == 'p' else 18432
        if x.conflict:
            total += 84000 + (effect if x.offset else 0)
        row = dict.fromkeys(WORDS, '00000000')
        row.update(layout=name, repeat=repeat, rom_sha256=image, digest='0'*64)
        for case in score.VISITS:
            row[f'sum_{case}'] = f'{total:08x}'
            row[f'ones_{case}'] = '00000800' if repeat == '1' else '00000000'
        yield row


def classify(rows, calibration=False):
    buf = io.StringIO()
    w = csv.DictWriter(buf, HEADER)
    w.writeheader()
    w.writerows(rows)
    buf.seek(0)
    return score.report(buf, calibration)['classification']


class PairedEndpoints(unittest.TestCase):
    def test_half_rate_identity(self):
        mask = (1 << 32) - 1
        for clock in [0, 1, 2, (1 << 32)-1, (1 << 33)-1]:
            def pair(t):
                return ((t//2 & mask) + ((t+1)//2 & mask)) & mask
            for width in (1, 9, 10, 41, 48, 207):
                self.assertEqual((pair(clock+width) - pair(clock)) & mask, width)

    def test_program(self):
        self.assertEqual(len(cq.inventory()), 12)
        for layout in cq.LAYOUTS.values():
            program = cq.expected(layout)
            pc = dict(zip(range(0xd40, 0xf20, 4), cq.cw.BLOCK.unpack(program)))
            end = 0xe04 if layout.kind == 'p' else 0xe00
            self.assertEqual([a for a, w in pc.items() if w >> 16 & 0xffe0 == 0x4000],
                             [0xde0, 0xde4, 0xde8, end, end+4, end+8])
            self.assertEqual([a for a, w in pc.items() if w >> 26 == 0x23], [0xdc0, 0xdf0, 0xe50])
            self.assertEqual([pc[a] for a in range(0xe40, 0xe50, 4)],
                             [0x012d4821, 0x016c5821, 0x01697023, 0x01ee7821])
            self.assertEqual(0xe6c + ((pc[0xe68] & 65535)-65536)*4, 0xdc0)
            broken = bytearray(program)
            broken[end-0xd40] ^= 1
            with self.assertRaises(ValueError):
                cq.guard(layout, broken)
            if shutil.which('mips-linux-gnu-as') and shutil.which('mips-linux-gnu-objcopy'):
                self.assertEqual(cq.assemble(layout), program)

    def test_signed_bands(self):
        for delta, label in ((1024, 'neutral'), (-1024, 'neutral'), (2048, 'upper_delay'),
                             (-2048, 'reverse_delay'), (1025, 'unresolved'), (-2047, 'unresolved')):
            self.assertEqual(classify(fixture(delta)), label)
        self.assertEqual(classify(fixture(calibration=True), True), 'unresolved')

    def test_strict_input(self):
        rows = list(fixture())
        for bad in (rows[:-1], rows + rows[:1], [dict(rows[0], rom_sha256='0'*64)] + rows[1:],
                    [dict(rows[0], sum_2011='0')] + rows[1:]):
            with self.assertRaises(ValueError):
                classify(bad)

    def test_controls(self):
        for key, value in [('sum_2011', 18433), ('data_2015', 1), ('marker_2011', 3), ('ones_2015', 2049)]:
            rows = list(fixture())
            rows[0][key] = f'{value:08x}'
            self.assertEqual(classify(rows), 'unresolved')
        rows = list(fixture())
        for row in rows:
            if row['layout'].startswith('cq-p') and row['layout'].endswith('miss'):
                row['sum_2011'] = f'{102432:08x}'
        self.assertEqual(classify(rows), 'unresolved')

    def test_mixed_or_outlier(self):
        rows = list(fixture())
        rows[-1]['sum_2015'] = f'{103457:08x}'
        self.assertEqual(classify(rows), 'unresolved')
        for row in rows:
            if row['layout'] == 'cq-b8-miss':
                row['sum_2015'] = f'{104480:08x}'
        self.assertEqual(classify(rows), 'unresolved')
