"""Mirrored upper-memory placements, identity checks and classifier controls."""
import csv
import io
import unittest

import critical_expansion as ce
import critical_expansion_score as score
from critical_phase_score import HEADER, WORDS, VISITS
from critical_bank import expected, guard


def sample(split=90000, remote=90000, calibration=False, bad=None, same=104000):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, HEADER)
    writer.writeheader()
    for (name, repeat), rom in score.trials(calibration).items():
        row = dict.fromkeys(WORDS, '00000000')
        row.update(layout=name, repeat=repeat, rom_sha256=rom, digest='0'*64)
        count = dict(hot=18432, same=same, split=split, remote=remote)[ce.LAYOUTS[name].state]
        for case in VISITS:
            row[f'sum_{case}'] = f'{count:08x}'
        if name == 'ce-y0-remote' and repeat == '3' and bad:
            row.update(bad)
        writer.writerow(row)
    stream.seek(0)
    return score.report(stream, calibration)


class UpperMemory(unittest.TestCase):
    def test_scratch(self):
        rows = ce.inventory()
        self.assertEqual(len(rows), 8)
        for name, x in ce.LAYOUTS.items():
            row = rows[name]
            prime, target, other = [int(row[k + '_pa'], 16) for k in ('prime', 'request', 'other')]
            self.assertEqual(target, 0x600c40 if x.kind == 'x' else 0x700c40)
            self.assertEqual(target ^ other, 8)
            delta = dict(hot=0, same=0x2000, split=0x102000, remote=0x402000)
            self.assertEqual(target ^ prime, delta[x.state])
            guard(x, expected(x))
            self.assertEqual(row['group'], 'held' if x.kind == 'y' else 'calibration')

    def test_labels(self):
        for split, remote, primary, secondary in [
            (90000, 90000, 'faster', 'neutral'), (90000, 94096, 'faster', 'slower'),
            (104000, 104000, 'neutral', 'neutral'), (104000, 90000, 'unresolved', 'faster'),
            (108096, 108096, 'slower', 'neutral'), (90000, 92049, 'faster', 'unresolved')
        ]:
            r = sample(split, remote)
            self.assertEqual((r['classification'], r['remote_vs_split']), (primary, secondary))

    def test_absolute_transfer(self):
        good = sample(87040, 86016, same=103424)
        self.assertEqual(good['transfer'], dict(total=36, passed=36, classification='within_band'))
        bad = sample(87040, 86016, same=103424, bad={'sum_2015': f'{86015:08x}'})
        self.assertEqual(bad['transfer'], dict(total=36, passed=35, classification='unresolved'))
        self.assertEqual(bad['classification'], good['classification'])
        incomplete = sample(87040, 87040, True, same=102400)
        self.assertEqual(incomplete['transfer']['classification'], 'unresolved')

    def test_controls(self):
        for r in (sample(calibration=True), sample(bad={'marker_2011': '00000001'}), sample(remote=20000)):
            self.assertEqual(r['classification'], 'unresolved')
            self.assertEqual(r['remote_vs_split'], 'unresolved')
        with self.assertRaises(ValueError):
            sample(bad={'rom_sha256': 'a'*64})
