"""Checks for paired warmup, endpoint placement, replay masks and the CLI."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import patch

import critical_interleave as ci
import critical_page as cg


def sequence(sums=(18432, 18432), masks=(0, 0)):
    rows = {key: (0, 0) for key in ci.KEYS}
    for visit in (2011, 2015):
        rows[visit, 0], rows[visit, 1] = sums, masks
    return list(rows.values())


class Interleave(unittest.TestCase):
    def test_program(self):
        self.assertEqual(len(ci.inventory()), 6)
        for x in ci.LAYOUTS.values():
            code = ci.expected(x)
            ci.guard(x, code)
            ops = ci.cw.BLOCK.unpack(code)
            self.assertEqual((ops[16], ops[107]), (0x34080040, 0x34081000))
            self.assertEqual(ops[20:24], (0x340f0000, 0x34180000, 0x34190000, 0x34020000))
            self.assertEqual(ops[105:110], (0x10200004, 0, 0x34081000, 0x1000ffa7, 0x34010000))
            for i, pad in enumerate(x.pads):
                start = 25 + i*40
                arm = ops[start:start+40]
                self.assertEqual(arm[0], 0x8cad2c40 if x.conflict else 0x8cad0c40)
                self.assertEqual(arm[5], 0x2508ffff)
                self.assertEqual(arm[38:], (0x1500ffb1 if i else 0x15000001, 0))
                page = cg.Phase('a', 0, 13 if x.conflict else None, pad)
                original = ci.cw.BLOCK.unpack(cg.expected(page))
                self.assertEqual(arm[7:22], original[40:55])
                self.assertEqual(arm[22:33], original[56:67])  # omit tally
                self.assertEqual(arm[33], 0x030ec021 if i else 0x01ee7821)
                self.assertEqual(arm[34:38], original[68:72])
            for i in range(120):
                bad = bytearray(code)
                bad[i*4] ^= 1
                with self.assertRaises(ValueError):
                    ci.guard(x, bad)
        with self.assertRaises(ValueError):
            ci.Layout('hot', '11').parameters()

    @unittest.skipUnless(shutil.which('mips-linux-gnu-as') and shutil.which('mips-linux-gnu-objcopy'),
                         'requires MIPS binutils')
    def test_assembly(self):
        self.assertEqual(len({ci.assemble(x) for x in ci.LAYOUTS.values()}), 6)

    def test_replay(self):
        x = ci.LAYOUTS['ci-x13-00']
        good = sequence()
        for bad in [sequence((1, 0)), sequence((0, 1)), sequence(masks=(1, 0)),
                    sequence(masks=(0, 1)), good[:-1]]:
            with self.assertRaises(ValueError):
                ci.diagnostic(x, [bad, bad], True)
        legacy = sequence(masks=(3, 0))
        self.assertEqual(ci.inspect(x, [legacy, legacy], False)['samples'][0][-2:], [3, 0])
        altered = good.copy()
        altered[ci.KEYS.index((2020, 0))] = (0, 30)
        with self.assertRaises(ValueError):
            ci.inspect(x, [good, altered], True)
        self.assertEqual(ci.diagnostic(x, [good, altered], True)['unresolved'],
                         [[(2020, 0), (0, 0), (0, 30)]])

    def test_cli(self):
        with patch.object(sys, 'argv', ['ci', 'build', 'k4', 'images']), patch.object(ci, 'images') as build:
            ci.main()
            self.assertEqual(build.call_args.args[:2], (Path('k4'), Path('images')))
        buf = io.StringIO()
        argv = ['ci', 'replay', __file__, 'images', '--pipeline', '--diagnostic']
        with patch.object(sys, 'argv', argv), patch.object(ci, 'replay', return_value=sequence()) as run:
            with contextlib.redirect_stdout(buf):
                ci.main()
        self.assertEqual(run.call_count, 12)
        self.assertTrue(all(c.args[3] and c.kwargs['warm'] for c in run.call_args_list))
        self.assertEqual([c.args[4] for c in run.call_args_list], [False, True]*6)
        self.assertEqual([json.loads(s)['layout'] for s in buf.getvalue().splitlines()], list(ci.LAYOUTS))

    def test_retained_replays(self):
        for mode in ('default', 'pipeline'):
            path = ci.restore.TABLES/f'critical-interleave-{mode}.jsonl'
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([r['layout'] for r in rows], list(ci.LAYOUTS))
            for row in rows:
                x = ci.LAYOUTS[row['layout']]
                timed = mode == 'pipeline'
                self.assertIs(row['pipeline'], timed)
                self.assertEqual(len(row['samples']), 4)
                self.assertEqual(len(row['unresolved']), int(timed and x.conflict))
                for first, second, marker, data in row['samples']:
                    self.assertEqual((marker, data), (0 if timed else 3, 0))
                    if not timed or not x.conflict:
                        self.assertEqual([first, second], [(9+p if timed else 16+2*p)*2048 for p in x.pads])
