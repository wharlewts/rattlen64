"""Phase protocol controls, independent of any later console measurements."""
import csv
import io
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import critical_phase as cp
import critical_phase_score as score
from timer_prefix import KEYS


def fixture(effect=0, calibration_only=False):
    for (name, repeat), image in score.trials(calibration_only).items():
        x = cp.LAYOUTS[name]
        ones = 1024 if x.marked and x.extra else 0
        if x.conflict:
            total = 52000 + (effect if x.offset else 0)
        else:
            total = {'l': 8192, 'p': 10240}.get(x.kind, 9216)
        row = dict.fromkeys(score.WORDS, '00000000')
        row.update(layout=name, repeat=repeat, rom_sha256=image, digest='0'*64)
        for case in score.VISITS:
            row[f'sum_{case}'] = f'{total:08x}'
            row[f'ones_{case}'] = f'{ones:08x}'
        yield row


def report(rows, calibration_only=False):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=score.HEADER)
    writer.writeheader()
    writer.writerows(rows)
    buf.seek(0)
    return score.report(buf, calibration_only)


class TestCriticalPhase(unittest.TestCase):
    @unittest.skipUnless(shutil.which('mips-linux-gnu-as') and shutil.which('mips-linux-gnu-objcopy'),
                         'requires MIPS binutils')
    def test_assembly(self):
        for layout in cp.LAYOUTS.values():
            instructions = cp.cw.BLOCK.unpack(cp.assemble(layout))
            pc = {0xd40+i*4: w for i, w in enumerate(instructions)}
            reads = [a for a, w in pc.items() if w >> 21 == 0x200]
            end = 0xe04 if layout.kind == 'p' else 0xe00
            start = [0xde0, 0xde4, 0xde8] if layout.marked else [0xde0]
            self.assertEqual(reads, start + [end])
            self.assertFalse(any(w >> 21 == 0x204 for w in instructions))
            self.assertEqual([a for a, w in pc.items() if w >> 26 == 0x23],
                             [0xdc0, 0xdf0, 0xe18])
            self.assertEqual(pc[0xdf4], 0x01465026)
            self.assertEqual(pc[0xe28], 0x01697023)
            if layout.marked:
                self.assertEqual(pc[0xdfc], 0x01a96823)
                self.assertEqual(pc[0xe08], 0x39ce0001)
                self.assertEqual(pc[0xe10], 0x000d5042)
                self.assertEqual(pc[0xe1c], 0x030dc021)
            branch = 0xe38 if layout.extra else 0xe34
            self.assertEqual(pc[branch] >> 16, 0x1500)
            self.assertEqual(branch+4+4*((pc[branch] & 0xffff)-65536), 0xdc0)
            self.assertEqual(pc[branch+4], 0)

    def test_memory_guard(self):
        for layout in cp.LAYOUTS.values():
            words = cp.expected(layout)
            cp.guard(layout, words)
            bad = bytearray(words)
            bad[0xdf0-0xd40+3] ^= 8
            with self.assertRaises(ValueError):
                cp.guard(layout, bytes(bad))

    def test_pinned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for filename in ('critical-phase.csv', 'critical-phase-plan.json'):
                shutil.copy(cp.restore.TABLES/filename, root)
            for p in root.iterdir():
                original = p.read_bytes()
                p.write_bytes(original+b'\n')
                with patch.object(cp.restore, 'TABLES', root), self.assertRaises(ValueError):
                    cp.inventory()
                p.write_bytes(original)

    def test_legacy_negative_control(self):
        rows = [(16384, 2048) if k[1] == 0 else (3, 0) for k in KEYS]
        layout = cp.LAYOUTS['cp-m0-hot']
        cp.inspect(layout, [rows, rows], False)
        with self.assertRaises(ValueError):
            cp.inspect(layout, [rows, rows], True)
        with self.assertRaises(ValueError):
            cp.inspect(cp.LAYOUTS['cp-u0-hot'], [rows, rows], False)


class TestCriticalPhaseScore(unittest.TestCase):
    def test_contrasts(self):
        for effect, label in [(512, 'neutral'), (1024, 'upper_delay'),
                              (-1024, 'reverse_delay'), (513, 'unresolved')]:
            result = report(reversed(list(fixture(effect))))
            self.assertEqual(result['trials'], 60)
            self.assertEqual(result['classification'], label)

    def test_complete_sets(self):
        rows = list(fixture())
        for bad in [rows[1:], rows+rows[:1], [dict(rows[0], rom_sha256='0'*64)] + rows[1:],
                    [dict(rows[0], marker_2011='x')] + rows[1:]]:
            with self.assertRaises(ValueError):
                report(bad)
        with self.assertRaises(ValueError):
            report(rows, True)
        partial = report(fixture(calibration_only=True), True)
        self.assertEqual(partial['trials'], 36)
        self.assertEqual(partial['classification'], 'unresolved')

    def test_marker_gates(self):
        limits = cp.plan()
        locked, marked = [cp.LAYOUTS[k] for k in ('cp-l8-hot', 'cp-m0-hot')]
        self.assertEqual(score.individual(locked, 10240, 2048, 0, 0, limits), [])
        self.assertEqual(score.individual(locked, 9216, 1024, 0, 0, limits), ['locked'])
        self.assertEqual(score.individual(marked, 9216, 1024, 1, 2, limits), ['marker', 'data'])
        self.assertEqual(score.individual(marked, 9216, 896, 0, 0, limits), ['phase_relation'])
        self.assertEqual(score.individual(marked, 9216, 1088, 0, 0, limits), [])

    def test_failed_controls(self):
        for name, key, value, flag in [('cp-b0-miss', 'ones', 895, 'individual'),
                                       ('cp-m0-hot', 'marker', 1, 'individual'),
                                       ('cp-u8-miss', 'data', 1, 'individual'),
                                       ('cp-v0-miss', 'sum', 53000, 'observer'),
                                       ('cp-p0-hot', 'sum', 9216, 'padding')]:
            rows = list(fixture())
            trial = next(r for r in rows if r['layout'] == name)
            trial[key+'_2015'] = f'{value:08x}'
            result = report(rows)
            self.assertEqual(result['classification'], 'unresolved')
            self.assertEqual(result['visits'][2011]['classification'], 'neutral')
            self.assertFalse(result['visits'][2015]['controls'][flag])

    def test_replayed_nonce(self):
        with patch.object(score, 'sealed', return_value=({}, {})), \
                patch.object(score, 'verify', return_value='0123456789abcdef'), \
                patch.object(score, 'wire', return_value=[(0, 0)]*len(KEYS)):
            with self.assertRaisesRegex(ValueError, 'repeated nonce'):
                list(score.reduce_runs(Path('.')))
