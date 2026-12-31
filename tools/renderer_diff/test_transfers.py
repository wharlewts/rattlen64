"""Offline regression checks for the paired external oracle and R1 receipts."""

from copy import deepcopy
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

import transfers as t


class TransfersTest(unittest.TestCase):
    def test_oracle_pair(self):
        # Hash the reconstructed buffers against the two independent captures.
        regular, first = t.vector(0x24)
        flipped, second = t.vector(0x25)
        self.assertEqual(t.digest(regular), '09587f76f99abe2ba07faa372fa9bfa3bb9f1b9187e207e0583d9cb2a2bc9749')
        self.assertEqual(t.digest(flipped), 'dbe50509ea124af148e4cfd3b2727ce38f8b22f10d0c3fbea21d80927d2e6405')
        self.assertEqual(t.digest(first), '5c186e178aca4e4e6be5557a5107ef48d07420945bbea307fa9e42a95b9c1843')
        self.assertEqual(t.digest(second), '1b22ef6d91d7bbebe66d8056d0fd0c5eca4be847d96eb2a40e92331dc516c8a6')
        self.assertEqual(t.digest(t.TEXTURE), 'ae4fb9de3d06923695ccc6db08a4903b9582e33e1400b10b534efa3a1e992055')
        for opcode, wrong in ((0x24, second), (0x25, first)):
            with patch('transfers.draws.subprocess.run', side_effect=self.output(wrong)):
                with self.assertRaisesRegex(ValueError, rf'{opcode:#04x} first incorrect pixel \(1,0\)'):
                    t.rectangle(None, opcode)

    def test_joint_fault(self):
        with tempfile.TemporaryDirectory() as folder:
            runner = Path(folder) / 'runner'
            runner.write_text("""#!/usr/bin/env python3
from pathlib import Path
import sys
cmd, out, report, ramflag, ram, texflag, tex = sys.argv[1:]
assert (report, ramflag, texflag) == ('--report', '--init-rdram', '--init-tmem')
op = Path(cmd).read_bytes()[48]
out = Path(out)
out.write_bytes(Path(__file__).with_name(str(op ^ 1)).read_bytes())
out.with_suffix('.tmem').write_bytes(Path(tex).read_bytes()[:-1] + b'Z')
print('DP 72 72 1')
print('RDP_REFERENCE_REPLAY_OK')
""")
            runner.chmod(0o700)
            for op in (36, 37):
                (runner.parent / str(op)).write_bytes(t.vector(op)[1])
            for op in (36, 37):
                with self.subTest(op=op), self.assertRaises(ValueError) as error:
                    t.rectangle(runner, op)
                message = str(error.exception)
                self.assertIn(f'{op:#04x} first incorrect pixel (1,0)', message)
                self.assertIn('4095', message)
                self.assertIn('5a', message)

    @staticmethod
    def output(ram):
        def submit(argv, **kwargs):
            argv[2].write_bytes(ram)
            argv[2].with_suffix('.tmem').write_bytes(t.TEXTURE)
            return CompletedProcess(argv, 0, stdout=b'DP 72 72 1\nRDP_REFERENCE_REPLAY_OK\n')
        return submit

    def test_pitch_and_guards(self):
        _, expected = t.vector(0x25)
        for offset, location in ((19, r'pixel \(3,2\)'), (4, 'guard byte 1048580'),
                                 (-1, 'guard byte 1048575')):
            damaged = bytearray(expected)
            damaged[t.BASE + offset] ^= 1
            with patch('transfers.draws.subprocess.run', side_effect=self.output(damaged)):
                with self.assertRaisesRegex(ValueError, location):
                    t.rectangle(None, 0x25)

    def test_changed_source(self):
        case = dict(case='block-16-0', commands='00' * 24, tmem_sha256='0' * 64)
        with patch('transfers.seeded.run', return_value=b'abX'):
            with self.assertRaisesRegex(ValueError, 'block-16-0: changed source RAM'):
                t.transfer(None, case, b'abc')

    def test_receipt(self):
        receipt = json.loads(t.DRAW_RECEIPT.with_name('seeded-transfers.json').read_text())
        self.assertEqual(len(receipt['transfers']), 84)
        self.assertEqual([r['opcode'] for r in receipt['rectangles']], [36, 37])
        for field, key, value in (('identity', 'crates_sha256', '0' * 64),
                                  ('transfers', 0, receipt['transfers'][1]),
                                  ('rectangles', 1, receipt['rectangles'][0]),
                                  ('rectangle_seed', 'sync_count', True),
                                  ('boundary', 'submission', None)):
            invalid = deepcopy(receipt)
            invalid[field][key] = value
            with self.assertRaises(ValueError):
                t.verify_seeded.compare(invalid, receipt)
