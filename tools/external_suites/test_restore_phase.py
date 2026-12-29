"""Identity, observer and prediction checks without physical capture access."""
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from masked_capture import FIELDS
import restore
import restore_fill
import restore_phase as phase
from restore_phase_score import report, score


def fixture():
    for name, p in phase.inventory().items():
        row = dict.fromkeys(FIELDS, '00000000')
        row.update(layout=name, rom_sha256=p['rom_sha256'], digest='0'*64,
                   before='ffffffff', before2011='0000001a' if name.startswith('ph98')
                   and name.endswith('first') else 'ffffffff')
        if p['detail'] == 'Cause':
            row.update(cause='00008000', cause2011='00008000')
        else:
            # Subtraction across a 24-bit counter wrap can sign-fill the upper byte.
            row.update(cause='00000020', cause2011='ff000044' if name.endswith('first')
                       else '00000020')
        for repeat in '123':
            yield dict(row, repeat=repeat)


class PhaseControls(unittest.TestCase):
    def test_frozen(self):
        table = phase.inventory()
        previous = restore_fill.inventory()
        for arm in ('first', 'both'):
            for key in ('rom_sha256', 'silent_sha256'):
                self.assertEqual(table['ph98-'+arm][key], previous['g10-'+arm][key])
        with tempfile.TemporaryDirectory() as out:
            name = 'restore-phase.csv'
            (Path(out)/name).write_bytes((restore.TABLES/name).read_bytes() + b'\n')
            with patch.object(restore, 'TABLES', Path(out)), self.assertRaisesRegex(ValueError, 'frozen'):
                phase.inventory()

    @unittest.skipUnless(shutil.which('mips-linux-gnu-as') and shutil.which('mips-linux-gnu-objcopy'),
                         'requires MIPS binutils')
    def test_emitted_words(self):
        for layout in phase.LAYOUTS.values():
            words = phase.BLOCK.unpack(phase.assemble(layout))
            pc = {0x80000e54 + 4*i: word for i, word in enumerate(words)}
            self.assertEqual(pc[layout.sample_pc], 0x400f4800)
            self.assertEqual(pc[0x80000e74], 0x40884800)
            self.assertEqual(pc[0x80000e9c], 0x408a4800)
            self.assertEqual(pc[0x80000e90], 0)
            loads = [k for k, w in pc.items() if w >> 26 == 0x23]
            self.assertEqual(loads, [0x80000e68, 0x80000ea4] if layout.paired else [])
            for addr in loads:
                for offset in (-4, 4):
                    self.assertNotEqual(pc[addr+offset] >> 21, 0x40800000 >> 21)

    def test_observer(self):
        normal = [(0, 0)] * len(phase.KEYS)
        silent = normal.copy()
        silent[phase.KEYS.index((2015, 0))] = (0, 1)
        paired = phase.LAYOUTS['ph94dp-first']
        self.assertEqual(phase.inspect(paired, normal, silent), [(2015, 0)])
        with self.assertRaises(ValueError):
            phase.inspect(phase.LAYOUTS['ph94-first'], normal, silent)
        for key, value in [((2011, 0), (1, 0)), ((2015, 1), (0, 1))]:
            bad = normal.copy()
            bad[phase.KEYS.index(key)] = value
            with self.assertRaises(ValueError):
                phase.inspect(paired, normal, bad)

    def test_groups(self):
        rows = list(fixture())
        scores = report(reversed(rows))
        self.assertEqual(scores['calibration'], report(rows[:12], True)['calibration'])
        for group, n in [('calibration', 3), ('held', 0)]:
            self.assertEqual(scores[group]['matches'], 12)
            self.assertEqual(scores[group]['residual_matches'], n)
            self.assertEqual(scores[group]['residual_trials'], n)
        with self.assertRaises(ValueError):
            report(rows, True)
        for trials in (rows[:-1], rows + [rows[0]], [dict(rows[0], rom_sha256='0'*64)] + rows[1:]):
            with self.assertRaises(ValueError):
                report(trials)

    def test_residual(self):
        row = next(r for r in fixture() if r['layout'] == 'ph98dp-first')
        prediction = phase.inventory()[row['layout']]
        self.assertEqual(score(row, prediction)['residual'], 0)
        near = dict(row, before2011='00000019', cause2011='00000046')
        self.assertEqual(score(near, prediction)['residual'], 10)
        self.assertEqual(score(near, prediction)['misses'], [])
        far = dict(row, cause2011='00000048')
        self.assertEqual(score(far, prediction)['misses'], ['residual'])
        dead = score(dict(row, cause='00000000'), prediction)
        self.assertIn('intervals', dead['misses'])

    def test_independent_misses(self):
        rows = list(fixture())
        rows[0]['cause2011'] = '00000000'
        rows[-1]['before2011'] = '00000000'
        result = report(rows)
        self.assertFalse(result['calibration']['controls_match'])
        self.assertEqual(result['calibration']['count_matches'], 12)
        self.assertTrue(result['held']['controls_match'])
        self.assertEqual(result['held']['count_matches'], 11)
        self.assertEqual(result['held']['observations'][-1]['misses'], ['count_delta'])
