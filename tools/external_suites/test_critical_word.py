"""Synthetic checks for the bounded clean-victim timing protocol."""
import csv
import io
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import critical_word as cw
import critical_word_score as score
from timer_prefix import KEYS


def samples(effect=0, calibration=False):
    """Offset 8 has effect extra ticks on misses. Pad adds one tick."""
    for (name, repeat), image in score.trials(calibration).items():
        layout = cw.LAYOUTS[name]
        ticks = 5 + layout.pad//2
        if layout.conflict:
            ticks += 20 + (effect if layout.offset else 0)
        row = dict.fromkeys(score.WORDS, '00000000')
        row.update(layout=name, repeat=repeat, rom_sha256=image, digest='0'*64)
        for case in score.VISITS:
            row[f'sum_{case}'] = f'{cw.ITERATIONS*ticks:08x}'
        yield row


def report(rows, calibration=False):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=score.HEADER)
    writer.writeheader()
    writer.writerows(rows)
    stream.seek(0)
    return score.report(stream, calibration)


class CriticalProgram(unittest.TestCase):
    @unittest.skipUnless(shutil.which('mips-linux-gnu-as') and shutil.which('mips-linux-gnu-objcopy'),
                         'requires MIPS binutils')
    def test_program(self):
        for layout in cw.LAYOUTS.values():
            data = cw.assemble(layout)
            cw.guard(layout, data)
            pc = {0xd40+4*i: x for i, x in enumerate(cw.BLOCK.unpack(data))}
            self.assertEqual(pc[0xde0], 0x40094800)
            self.assertEqual(pc[0xe00+4*layout.pad], 0x400b4800)
            self.assertEqual(pc[0xdf4], 0x01465026)  # XOR immediately consumes requested LW
            self.assertEqual(pc[0xdf0] ^ pc[0xe18], 0x00060008)
            self.assertEqual(pc[0xe44] & 0xffff, cw.ITERATIONS)
            self.assertEqual(pc[0xd80] & 0xffff, cw.plan()['warmup'])
            self.assertFalse(any(word >> 21 == 0x204 for word in pc.values()))  # MTC0
            for branch, target in [(0xe34, 0xdc0), (0xe3c, 0xe50), (0xe48, 0xda0)]:
                offset = ((pc[branch] & 0xffff) ^ 0x8000) - 0x8000
                self.assertEqual(branch+4+4*offset, target)

    def test_addresses(self):
        tags = {pa >> 13 for pa in cw.SCRATCH}
        self.assertEqual(tags, {0x100, 0x101})
        self.assertEqual({(pa >> 4) & 511 for pa in cw.SCRATCH}, {0xc4})
        self.assertTrue(all(0x200000 <= pa < 0x210000 for pa in cw.SCRATCH))
        for layout in cw.LAYOUTS.values():
            p = layout.parameters()
            self.assertEqual(p['REQUEST'] ^ p['OTHER'], 8)
            self.assertEqual(p['PRIME'] ^ layout.target, 0x2000 if layout.conflict else 0)
        layout = cw.LAYOUTS['cw-a8-miss']
        for i, word in [(1, 0x3c08a000), (8, 0xad090000), (44, 0x8caa0000), (40, 0)]:
            changed = list(cw.BLOCK.unpack(cw.expected(layout)))
            changed[i] = word
            with self.assertRaises(ValueError):
                cw.guard(layout, cw.BLOCK.pack(*changed))

    def test_pins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('critical-word.csv', 'critical-word-plan.json'):
                shutil.copy(cw.restore.TABLES/name, root)
            for src in root.iterdir():
                original = src.read_bytes()
                src.write_bytes(original+b'\n')
                with patch.object(cw.restore, 'TABLES', root), self.assertRaises(ValueError):
                    cw.inventory()
                src.write_bytes(original)

    def test_observer(self):
        base = [(1, 0) if case in score.VISITS and i == 0 else (0, 0) for case, i in KEYS]
        mirror = base.copy()
        mirror[KEYS.index((2011, 0))] = (2, 0)
        cw.inspect(cw.LAYOUTS['cw-b8-miss'], [base, mirror])
        with self.assertRaises(ValueError):
            cw.inspect(cw.LAYOUTS['cw-b8-hot'], [base, mirror])
        mirror[KEYS.index((2015, 1))] = (0, 1)
        with self.assertRaises(ValueError):
            cw.inspect(cw.LAYOUTS['cw-a8-miss'], [mirror, mirror])


class CriticalScoring(unittest.TestCase):
    def test_contrasts(self):
        for effect, label in [(0, 'neutral'), (1, 'upper_delay'), (-1, 'reverse_delay')]:
            result = report(reversed(list(samples(effect))))
            self.assertEqual(result['classification'], label)
            self.assertEqual(result['trials'], 36)
        self.assertEqual(score.classify((0, 1024), cw.plan()), 'unresolved')
        self.assertEqual(score.subtract((2, 6), (0, 3)), (-1, 6))

    def test_calibration_cannot_resolve(self):
        rows = list(samples(calibration=True))
        self.assertEqual(report(rows, True)['classification'], 'unresolved')
        with self.assertRaises(ValueError):
            report(rows)
        with self.assertRaises(ValueError):
            report(samples(), True)

    def test_controls_and_effects(self):
        for layout, total in [('cw-a8-hot', 6), ('cw-a8-miss', 5), ('cw-p0-hot', 5),
                              ('cw-b8-miss', 26)]:
            rows = list(samples())
            for row in rows:
                if row['layout'] == layout:
                    row['sum_2015'] = f'{total*cw.ITERATIONS:08x}'
            result = report(rows)
            self.assertEqual(result['visits'][2011]['classification'], 'neutral')
            self.assertEqual(result['classification'], 'unresolved')

    def test_complete_trials(self):
        rows = list(samples())
        for bad in [rows[1:], rows+rows[:1], [dict(rows[0], rom_sha256='0'*64)] + rows[1:],
                    [dict(rows[0], sum_2011='bad')] + rows[1:]]:
            with self.assertRaises(ValueError):
                report(bad)
        for key in score.WORDS:
            if key.startswith('sum'):
                continue
            result = report([dict(rows[0], **{key: '00000001'})] + rows[1:])
            self.assertEqual(result['classification'], 'unresolved')
            errors = result['visits'][int(key[-4:])]['errors']
            self.assertEqual(errors[0][2], key[:-5])

    def test_nonce_reuse(self):
        with patch.object(score, 'sealed', return_value=({}, {})), \
                patch.object(score, 'verify', return_value='0123456789abcdef'), \
                patch.object(score, 'wire', return_value=[(0, 0)]*len(KEYS)):
            with self.assertRaisesRegex(ValueError, 'repeated nonce'):
                list(score.reduce_runs(Path('.')))
