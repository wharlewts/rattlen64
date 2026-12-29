"""Controls for the RDRAM bank contrast."""
import csv
import io
import shutil
import unittest

import critical_bank as cb
import critical_bank_score as score
from critical_phase_score import HEADER, WORDS


def fixture(effect=0, calibration=False):
    for (name, repeat), image in score.trials(calibration).items():
        x = cb.LAYOUTS[name]
        total = 18432 if not x.conflict else 104000 + (effect if x.split else 0)
        row = dict.fromkeys(WORDS, '00000000')
        row.update(layout=name, repeat=repeat, rom_sha256=image, digest='0'*64)
        for case in (2011, 2015):
            row[f'sum_{case}'] = f'{total:08x}'
            row[f'ones_{case}'] = '00000400'
        yield row


def classify(rows, calibration=False):
    buf = io.StringIO()
    w = csv.DictWriter(buf, HEADER)
    w.writeheader()
    w.writerows(rows)
    buf.seek(0)
    return score.report(buf, calibration)['classification']


class BankContrast(unittest.TestCase):
    def test_addresses(self):
        images = cb.inventory()
        self.assertEqual(len(images), 12)
        for name, x in cb.LAYOUTS.items():
            row = images[name]
            prime, target, other = [int(row[k+'_pa'], 16) for k in ('prime', 'request', 'other')]
            self.assertEqual(((prime ^ target) >> 4) & 511, 0)
            self.assertEqual((prime ^ target) >> 20, int(x.split))
            self.assertEqual(prime ^ (target & ~15), {'same': 8192, 'hot': 0, 'split': 0x102000}[x.state])
            self.assertEqual(other ^ target, 8)
            self.assertEqual(target >> 20, 2 if x.kind == 'a' else 3)
            self.assertEqual(target & 15, x.offset)
            self.assertEqual(row['group'], 'calibration' if x.kind == 'a' else 'held')

    def test_words(self):
        for x in cb.LAYOUTS.values():
            program = cb.expected(x)
            cb.guard(x, program)
            self.assertEqual(program[37*4:], cb.cq.expected(cb.reference(x))[37*4:])
            for i in (2, 5, 12, 32, 33, 44, 68):
                bad = bytearray(program)
                bad[i*4+3] ^= 16
                with self.assertRaises(ValueError):
                    cb.guard(x, bad)
            if shutil.which('mips-linux-gnu-as') and shutil.which('mips-linux-gnu-objcopy'):
                self.assertEqual(cb.assemble(x), program)

    def test_bands(self):
        for effect, expected in ((-4096, 'split_faster'), (4096, 'same_faster'), (2048, 'neutral'),
                                 (-2048, 'neutral'), (2049, 'unresolved'), (-4095, 'unresolved')):
            self.assertEqual(classify(fixture(effect)), expected)
        self.assertEqual(classify(fixture(-4096, True), True), 'unresolved')

    def test_bad_record(self):
        rows = list(fixture())
        for bad in (rows[:-1], rows + rows[:1], [dict(rows[0], rom_sha256=rows[-1]['rom_sha256'])] + rows[1:]):
            with self.assertRaises(ValueError):
                classify(bad)

    def test_controls(self):
        for key, value in [('sum_2011', 18433), ('data_2015', 1), ('marker_2011', 3), ('ones_2015', 2049)]:
            rows = list(fixture())
            rows[0][key] = f'{value:08x}'
            self.assertEqual(classify(rows), 'unresolved')
        for total in (60000, 105000, 32000):
            rows = list(fixture(-5000))
            rows[-1]['sum_2015'] = f'{total:08x}'
            expected = 'split_faster' if total == 60000 else 'unresolved'
            self.assertEqual(classify(rows), expected)
