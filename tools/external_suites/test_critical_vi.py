"""Independent instruction checks for VI entry, restoration and skipped writes."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import patch

import critical_vi as cv


def execute(layout, initial, errors=(0, 0, 0)):
    """Run the two wrappers with delayed branches and scripted MMIO read faults."""
    words = cv.cw.BLOCK.unpack(cv.expected(layout))
    regs = [0]*32
    writes = []
    ctrl = initial
    faults = iter((0, *errors))
    pc, nxt = 20, 21
    for _ in range(60):
        if pc == 24:
            regs[8:16] = [0]*8  # The original measurement changes these temporaries.
            regs[24] = 1024
            pc, nxt = 81, 82
        if pc == 99:
            return writes, regs[24]
        word = words[pc]
        op, rs, rt, rd = word >> 26, word >> 21 & 31, word >> 16 & 31, word >> 11 & 31
        imm = word & 65535
        a, b = regs[rs], regs[rt]
        pc, nxt = nxt, nxt+1
        if op in (1, 4, 5):
            if {1: bool(a & 0x80000000), 4: a == b, 5: a != b}[op]:
                nxt = pc + ((imm ^ 32768)-32768)
        elif op in (12, 14, 15):
            regs[rt] = {12: a & imm, 14: a ^ imm, 15: imm << 16}[op]
        elif op in (35, 43):
            if a + imm != 0xa4400000:
                raise ValueError('wrong MMIO address')
            if op == 35:
                regs[rt] = ctrl ^ next(faults)
            else:
                writes.append(b)
                ctrl = b
        elif op == 0 and word & 63 in (0, 37, 38):
            regs[rd] = {0: b << (word >> 6 & 31), 37: a | b, 38: a ^ b}[word & 63]
        elif word == 0x01400011:
            hi = a
        elif word == 0x01600013:
            lo = a
        elif word == 0x00005010:
            regs[rd] = hi
        elif word == 0x00005812:
            regs[rd] = lo
        elif word != 15:
            raise ValueError(hex(word))
    raise ValueError('no return to result stores')


def sequence(raw):
    return [(18432, raw) if k in ((2011, 0), (2015, 0)) else (0, 0) for k in cv.KEYS]


class VIWrapper(unittest.TestCase):
    def test_program(self):
        self.assertEqual(len(cv.inventory()), 6)
        for x in cv.LAYOUTS.values():
            code = cv.expected(x)
            cv.guard(x, code)
            self.assertEqual(code[96:324], cv.cg.expected(x.page())[96:324])
            for i in range(120):
                bad = bytearray(code)
                bad[i*4+3] ^= 1
                with self.assertRaises(ValueError):
                    cv.guard(x, bad)
        with self.assertRaises(ValueError):
            cv.Layout('hot', 'unknown').parameters()

    def test_mode_and_restore(self):
        for x in cv.LAYOUTS.values():
            for ctrl in (0x320e, 0x20e, 0x123426fe):
                self.assertEqual(execute(x, ctrl), ([(ctrl & ~3) | x.mode_bits, ctrl], 1024))
            for ctrl in (0, 0x320c, 0x320d, 0x320f, 0x310e, 0x3202):
                self.assertEqual(execute(x, ctrl), ([], 0x80000400))

    def test_readback_faults(self):
        x = cv.LAYOUTS['cv-a0-hot-blank']
        for faults, raw in [((2, 2, 0), 0x22400), ((0, 0, 2), 0x200400),
                            ((0, 0x100, 0x200), 0x21000400), ((0x80, 0x80, 0x80), 1024)]:
            self.assertEqual(execute(x, 0x320e, faults), ([0x320c, 0x320e], raw))
        self.assertEqual(cv.readback(0x22400), dict(ones=1024, skipped=False, setup=2, end=2, restore=0))
        for raw in (0x80000400, 0x22400, 0x200400, 0x21000400, 2049):
            with self.assertRaises(ValueError):
                cv.diagnostic(x, [sequence(raw), sequence(0x80000400)], True)

    @unittest.skipUnless(shutil.which('mips-linux-gnu-as') and shutil.which('mips-linux-gnu-objcopy'),
                         'requires MIPS binutils')
    def test_assembly(self):
        self.assertEqual(len({cv.assemble(x) for x in cv.LAYOUTS.values()}), 6)

    def test_cli(self):
        with patch.object(sys, 'argv', ['cv', 'build', 'k4', 'out']), patch.object(cv, 'images') as build:
            cv.main()
            self.assertEqual(build.call_args.args[:2], (Path('k4'), Path('out')))
        records = [sequence(1024), sequence(0x80000400)]*6
        buf = io.StringIO()
        argv = ['cv', 'replay', __file__, 'images', '--pipeline', '--diagnostic']
        with patch.object(sys, 'argv', argv), patch.object(cv, 'replay', side_effect=records) as run:
            with contextlib.redirect_stdout(buf):
                cv.main()
        self.assertTrue(all(c.args[3] and c.kwargs['warm'] for c in run.call_args_list))
        self.assertEqual([c.args[4] for c in run.call_args_list], [False, True]*6)
        self.assertEqual([json.loads(s)['layout'] for s in buf.getvalue().splitlines()], list(cv.LAYOUTS))

    def test_retained_replays(self):
        for mode in ('default', 'pipeline'):
            path = cv.restore.TABLES/f'critical-vi-{mode}.jsonl'
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([r['layout'] for r in rows], list(cv.LAYOUTS))
            for row in rows:
                timed = mode == 'pipeline'
                self.assertIs(row['pipeline'], timed)
                self.assertEqual(row['unresolved'], [])
                self.assertEqual(len(row['samples']), 4)
                for i, (_, raw, marker, data) in enumerate(row['samples']):
                    self.assertEqual((marker, data), (0 if timed else 3, 0))
                    self.assertEqual(raw, (1024 if timed else 2048) | (0x80000000 if i >= 2 else 0))
