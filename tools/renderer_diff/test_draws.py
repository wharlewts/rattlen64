"""Offline checks for full-memory diagnostics and their frozen draw inventory."""

import gzip
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from draws import differences, first_write, primitive, probe, replay_case, unique_keys
from first_texel import tap, trace


class DrawTest(unittest.TestCase):
    def test_spans(self):
        # The first span straddles the comparator's block boundary.
        prefix = bytes(65535)
        self.assertEqual(differences(prefix + b'abcd', prefix + b'xycz'),
                         dict(different_bytes=3, first_span=dict(
                             start=65535, end=65537, expected='6162', actual='7879')))
        self.assertEqual(differences(b'ab', b'ax'), dict(different_bytes=1, first_span=dict(
            start=1, end=2, expected='62', actual='78')))
        self.assertEqual(differences(prefix, prefix), dict(different_bytes=0))
        self.assertEqual(differences(b'a', b'ab'), dict(different_bytes=1, first_span=dict(
            start=1, end=2, expected='', actual='62')))
        self.assertEqual(differences(b'ab', b'axy'), dict(different_bytes=2, first_span=dict(
            start=1, end=3, expected='62', actual='7879')))

    def test_equal_value_write_and_neighbors(self):
        # Byte 1 was overwritten with its original value. Only byte 2 changed.
        self.assertEqual(first_write(b'abcd', b'abXd', bytes.fromhex('9e62589b')), (1, 3, 2))
        with self.assertRaises(ValueError):
            first_write(b'abcd', b'abXd', bytes.fromhex('9e62589a'))
        with self.assertRaises(ValueError):
            first_write(b'ab', b'ab', bytes.fromhex('9e9d'))

    def test_decode(self):
        draw = bytes.fromhex('2400000003000000 3400000000000000 2900000000000000')
        copy = bytes.fromhex('2f20000000000000')
        rect = primitive(copy + draw, 'copy')
        self.assertEqual((rect['shape'], rect['tile']), ('rectangle', 3))
        # A load opcode in payload is just data. A real load invalidates this panel.
        for bad in (copy + bytes.fromhex('3400000000000000') + draw,
                    copy + draw[:-8] + draw, copy + draw[:-1], copy + draw[:-8],
                    bytes.fromhex('2f00000000000000') + draw):
            with self.assertRaises(ValueError):
                primitive(bad, 'copy')

    def test_packed_neighbors_and_odd_row(self):
        # Base 0, stride 1 word. Row 1 swaps the two halves.
        tex = bytearray(4096)
        tex[8], tex[12] = 0x12, 0x9e
        self.assertEqual(tap(1 << 41, tex, 0, 1, 32)['texel'], 9)
        self.assertEqual(tap(1 << 41, tex, 1, 1, 32)['texel'], 14)

    def test_fractional_rectangle(self):
        # Last quarter of pixel (0, 0) lies beyond the right edge.
        draw = bytes.fromhex('2400300400000000 0010000800000000')
        state = {0x2f: 1 << 45, 0x3f: 1 << 51, (0x35, 0): 2 << 51, (0x32, 0): 0x4004}
        sample = trace(draw, state, 0, 0, 0, bytes(4096))
        self.assertEqual(sample['coverage_mask'], 0x77)
        self.assertEqual([tap['weight_32'] for tap in sample['taps']], [8, 16, 8])

    def test_receipt_key_collision(self):
        with self.assertRaises(ValueError):
            json.loads('{"cases": [], "cases": [1]}', object_pairs_hook=unique_keys)

    def test_fb4_perturbation_preserves_both_bytes(self):
        ram = bytes.fromhex('32237f67')
        clipped = bytes.fromhex('32000067')
        fault = bytes.fromhex('32000167')
        with patch('draws.seeded.run', side_effect=[clipped, fault]):
            with self.assertRaisesRegex(ValueError, 'TMEM perturbation'):
                probe(None, b'', ram, bytes(4096), b'\x00\x00', 1, 1, 1, 0,
                      {'offset': 0}, {'taps': []})

    def test_replay_faults(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            runner = root / 'runner'
            runner.write_text("""#!/usr/bin/env python3
from pathlib import Path
import sys
cmd, out = map(Path, sys.argv[1:3])
length = cmd.stat().st_size
ram = Path(sys.argv[sys.argv.index('--init-rdram') + 1]).read_bytes()
tex = Path(sys.argv[sys.argv.index('--init-tmem') + 1]).read_bytes()
phase, fault = Path(__file__).with_name('mode').read_text().split()
if phase == ('seed' if length == 8 else 'draw'):
    if fault == 'both':
        ram, tex = b'XY' + ram[2:], tex[:-1] + b'Z'
    elif fault == 'truncated':
        ram, tex = ram[:-1], tex + b'!'
    elif fault == 'extra':
        ram, tex = ram + b'!', tex[:-1]
    else:
        ram = b'XY' + ram[2:]
out.write_bytes(ram)
out.with_suffix('.tmem').write_bytes(tex)
if '--report' in sys.argv:
    print('DP', length, length, 1)
print('RDP_REFERENCE_REPLAY_OK')
""")
            runner.chmod(0o700)
            case = dict(case='fault', family='copy')
            ram = bytes(4194304)
            for label, ext, data in [('commands', '.dpc', bytes(16)), ('init_rdram', '.init_rdram.gz', ram),
                                     ('init_tmem', '.init_tmem.gz', bytes(4096)), ('expected_rdram', '.rdram.gz', ram)]:
                case[label + '_sha256'] = sha256(data).hexdigest()
                (root / ('fault' + ext)).write_bytes(data if ext == '.dpc' else gzip.compress(data))
            for phase in ('seed', 'draw'):
                for fault in ('ram', 'both', 'truncated', 'extra'):
                    with self.subTest(phase=phase, fault=fault):
                        (root / 'mode').write_text(phase + ' ' + fault)
                        with self.assertRaises(ValueError) as err:
                            replay_case(runner, root, case)
                        report = json.loads(str(err.exception))
                        self.assertEqual((report['case'], report['phase']), ('fault', phase))
                        self.check_fault(report, fault)

    def check_fault(self, report, fault):
        if fault in ('ram', 'both'):
            self.assertEqual(report['rdram']['first_span'], dict(start=0, end=2, expected='0000', actual='5859'))
            if fault == 'both':
                self.assertEqual(report['tmem']['first_span'], dict(start=4095, end=4096, expected='00', actual='5a'))
            return
        for key, size in [('rdram', 4194304), ('tmem', 4096)]:
            missing = (fault == 'truncated') == (key == 'rdram')
            start = size - int(missing)
            self.assertEqual(report[key]['first_span'], dict(start=start, end=start+1,
                             expected='00' if missing else '', actual='' if missing else '21'))
