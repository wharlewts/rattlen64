"""Synthetic negative controls for the masked Count experiment."""
import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest

import restore
from restore_replay import check, check_rate, clocks, inspect, nested, predictions
from timer_prefix import KEYS


class TestRestore(unittest.TestCase):
    def test_windows(self):
        words = [restore.expected(x) for x in restore.LAYOUTS.values()]
        self.assertEqual(len(set(words)), 53)
        base = restore.BLOCK.unpack(restore.expected(restore.CALIBRATION['base']))
        self.assertEqual(base[10:14], (0x1520fff8, 0, 0, 0x408a4800))
        gap8 = restore.BLOCK.unpack(restore.expected(restore.CALIBRATION['gap8']))
        self.assertEqual(gap8[10:14], (0x1520fff8, 0x400f4800, 0x408a4800, 0))
        flat = restore.BLOCK.unpack(restore.expected(restore.HOLDOUT['flat9']))
        self.assertEqual(flat[10:14], (0, 0, 0x400f4800, 0x408a4800))
        for bad in (restore.Layout(3, 8, ack=7), restore.Layout(4, 9, ack=9),
                    restore.Layout(4, 7), restore.Layout(4, 9, passes=2, branch=False),
                    restore.Clock(0, 9), restore.Clock(30_000, 12)):
            with self.assertRaises(ValueError):
                restore.expected(bad)
        with self.assertRaises(ValueError):
            restore.build(b'', restore.CALIBRATION['base'], bytes(76))

    @unittest.skipUnless(shutil.which('mips-linux-gnu-as') and
                         shutil.which('mips-linux-gnu-objcopy'), 'cross binutils required')
    def test_assembler(self):
        for layout in restore.LAYOUTS.values():
            self.assertEqual(restore.assemble(layout), restore.expected(layout))

    def test_frozen(self):
        images = restore.inventory()
        self.assertEqual(len(images), 53)
        frozen = predictions(images)
        self.assertEqual(len(frozen), 144)
        self.assertEqual(frozen['gap9', 'original']['cause'], '00000000')
        self.assertEqual(frozen['gap9', 'sample']['cause'], '00008000')
        self.assertEqual(frozen['high9', 'sample']['compare'], '80000000')
        self.assertEqual(frozen['before9', 'sample']['before'], '00000000')
        self.assertEqual(frozen['before9', 'sample']['cause'], '00008000')
        for name in restore.HOLDOUT:
            self.assertEqual(frozen[name, 'sample']['records_sha256'],
                             frozen[name, 'stall']['records_sha256'])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'bad.csv'
            path.write_bytes(b'')
            with self.assertRaises(ValueError):
                predictions(images, path)
            with self.assertRaises(ValueError):
                restore.inventory(path)
            (Path(tmp)/'next_order.z64').write_bytes(b'')
            with self.assertRaises(ValueError):
                restore.controls(Path(tmp))

    def test_issue_rate_discriminates_stall(self):
        values = {2015: {'dpc_delta': 200001}}
        check_rate(restore.CLOCKS['count60'], 'sample', True, values)
        check_rate(restore.CLOCKS['compare60'], 'stall', True, values)
        with self.assertRaises(ValueError):
            check_rate(restore.CLOCKS['count60'], 'stall', True, values)

    def test_nested(self):
        self.assertEqual(nested((0xff000031, 16))['excess'], 33)
        with self.assertRaises(ValueError):
            nested((15, 16))
        with self.assertRaises(ValueError):
            restore.expected(restore.Nested(5, 60_000))

    def test_observer(self):
        normal = [(0, 0)] * len(KEYS)
        quiet = normal.copy()
        quiet[KEYS.index((2015, 0))] = ((522 << 16) | 4, 0xff00000a)
        clock = inspect('count60', normal, quiet)
        self.assertEqual(clock['observer_differences'], [(2015, 0)])
        data = clock['next_order-silent'][2015]
        self.assertEqual((data['vi_delta'], data['dpc_delta']), (7, 10))
        with self.assertRaises(ValueError):
            clocks((525, 0))
        with self.assertRaises(ValueError):
            inspect('gap9', normal, quiet)
        with self.assertRaises(ValueError):
            inspect('count60', normal, quiet[:-1])
        quiet[0] = (1, 2)
        with self.assertRaises(ValueError):
            inspect('count60', normal, quiet)

    def test_full_digest_and_selected_fields(self):
        images = restore.inventory()
        frozen = predictions(images)
        expected = frozen['gap9', 'sample']
        values = {2015: [0xffffffff, 0x8000], 'epc': [0x8000131c, 0x8000131c]}
        out = dict(layout='gap9', next_order=values, digest=expected['records_sha256'])
        check(out, images['gap9'], frozen, 'sample', True, True)
        values['epc'][1] ^= 4
        with self.assertRaises(ValueError):
            check(out, images['gap9'], frozen, 'sample', True, True)
        values['epc'][1] ^= 4
        out['digest'] = hashlib.sha256(b'').hexdigest()
        with self.assertRaises(ValueError):
            check(out, images['gap9'], frozen, 'sample', True, True)
