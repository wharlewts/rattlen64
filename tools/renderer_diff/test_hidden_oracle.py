"""Fail-closed intake of matched RDP memory captures."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import hidden_baseline as baseline
import hidden_oracle as oracle
import seeded


def fake_receipt(folder, name):
    import json
    entry = dict(exit_code=0, log_sha256=oracle.digest((folder / oracle.log_name(name)).read_bytes()))
    results = {oracle.request_id(n): entry.copy() for n in oracle.inventory()['cases']}
    identity = dict(revision=oracle.REVISION, angrylion_revision=oracle.ANGRYLION_REVISION,
                    inventory_sha256=oracle.INVENTORY_SHA)
    doc = dict(identity=identity, results=results)
    (folder.parent / 'receipt.json').write_text(json.dumps(doc))
    return doc


class HiddenOracleTest(unittest.TestCase):
    def test_freeze(self):
        frozen = oracle.inventory()
        inputs = oracle.load_manifest()['inputs']
        self.assertEqual((len(frozen['rdp']), len(frozen['vi']), len(inputs)), (235, 24, 445))
        self.assertEqual(len(set(frozen['cases'])), 445)
        self.assertEqual(list(inputs), frozen['cases'])
        expanded, fill, loads = oracle.prior_panels()
        self.assertEqual((len(expanded), len(fill), len(loads)), (72, 20, 84))
        for name, hashes in expanded.items():
            self.assertEqual(hashes, {key: inputs[name][key] for key in hashes})
        for name, row in fill.items():
            self.assertEqual(row['rdram_sha256'], inputs[name]['rdram'])
        for name, row in loads.items():
            self.assertEqual(oracle.digest(bytes.fromhex(row['commands'])), inputs[name]['dpc'])

    def test_nonzero_hidden_witnesses(self):
        inputs = oracle.load_manifest()['inputs']
        zero = oracle.digest(bytes(2 << 20))
        for cycles in (1, 2):
            for i in range(8):
                row = inputs[f'combiner-{cycles}cycle-{i}']
                self.assertEqual(row['init_hidden'], zero)
                self.assertNotEqual(row['hidden'], zero)
        keep = inputs['coverage-save-image-read-0']
        self.assertNotEqual(keep['init_hidden'], zero)
        self.assertEqual(keep['init_hidden'], keep['hidden'])
        for suite in ('rasterization-aa', 'coverage-wrap-image-read',
                      'blender-fog-color-1cycle-rgba5551', 'blender-fog-color-2cycle-rgba5551'):
            row = inputs[suite + '-0']
            self.assertNotEqual(row['init_hidden'], row['hidden'])

    def test_transport(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / 'cases'
            root.mkdir()
            name = 'coverage-save-image-read-0'
            log = root / oracle.log_name(name)
            success = b'[INFO]: Running suite: coverage-save-image-read\n[INFO]: ====== PASSED ======\n'
            log.write_bytes(success)
            fake_receipt(root, name)
            def path(key):
                return root / f'{name}.{key}'
            for key, size in oracle.SIZES.items():
                path(key).write_bytes(bytes(size))
            path('dpc').write_bytes(seeded.SYNC)
            data = oracle.capture_bytes(root, name)
            hashes = {key: oracle.digest(buf) for key, buf in data.items()}
            self.assertEqual(data, oracle.read_case(root, name, hashes))
            for key in data:
                with self.subTest(key=key):
                    buf = data[key]
                    path(key).write_bytes(buf[:-1] + bytes([buf[-1] ^ 1]))
                    with self.assertRaisesRegex(ValueError, 'identity'):
                        oracle.read_case(root, name, hashes)
                    path(key).write_bytes(buf)
            for key in ('init_hidden', 'hidden'):
                for bad in (data[key][1:], data[key] + b'x', b'\x04' + data[key][1:]):
                    path(key).write_bytes(bad)
                    with self.assertRaises(ValueError):
                        oracle.capture_bytes(root, name)
                path(key).write_bytes(data[key])
            for bad in (success * 2, success + b'[ERROR]: broken', success.replace(b'save', b'zap'), b''):
                log.write_bytes(bad)
                with self.assertRaises(ValueError):
                    oracle.read_case(root, name, hashes)

    def test_missing_and_relabelled_cases(self):
        rows = [dict(case=n, suite=n.rsplit('-', 1)[0], hidden='unsupported', visible='exact')
                for n in oracle.inventory()['cases']]
        totals = baseline.totals(rows)
        self.assertEqual(totals['coverage_gate'], 'open')
        self.assertEqual(totals['hidden'], {'unsupported': 445})
        self.assertEqual(len(totals['suites']), 235)
        for change in (dict(hidden='exact'), dict(suite='fill-8'), dict(case=rows[1]['case'])):
            with self.assertRaises(ValueError):
                baseline.totals([{**rows[0], **change}] + rows[1:])
        with self.assertRaises(ValueError):
            baseline.totals(rows[:-1])
        self.assertEqual(baseline.submit(None, bytes(4096), {}), {'visible': 'unsupported_xbus_length'})

    def test_manifest_drift(self):
        import json
        from unittest.mock import patch
        original = oracle.load_manifest()
        with TemporaryDirectory() as root:
            bad = Path(root) / 'manifest.json'
            with patch.object(oracle, 'MANIFEST', bad):
                first = next(iter(original['inputs']))
                for key, value in [('revision', '0' * 40), ('inventory_sha256', '0' * 64),
                                   ('inputs', {first: original['inputs'][first]})]:
                    bad.write_text(json.dumps({**original, key: value}, indent=2) + '\n')
                    with self.assertRaises(ValueError):
                        oracle.load_manifest()
                bad.write_text('{"inputs": {}, "inputs": {}}')
                with self.assertRaises(ValueError):
                    oracle.load_manifest()

    def test_exit_and_log_binding(self):
        import json
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'cases'
            folder.mkdir()
            name = 'texture-load-tile-8-11'
            log = folder / oracle.log_name(name)
            log.write_bytes(b'[INFO]: Running suite: texture-load-tile-8\n[INFO]: ====== PASSED ======\n')
            for key, size in oracle.SIZES.items():
                (folder / f'{name}.{key}').write_bytes(bytes(size))
            (folder / f'{name}.dpc').write_bytes(seeded.SYNC)
            path = folder.parent / 'receipt.json'
            with self.assertRaises((ValueError, OSError)):
                oracle.capture_bytes(folder, name)
            receipt = fake_receipt(folder, name)
            result = receipt['results']['texture-load-tile-8-0']
            for code in (1, False, 0.0):
                result['exit_code'] = code
                path.write_text(json.dumps(receipt))
                with self.assertRaises(ValueError):
                    oracle.capture_bytes(folder, name)
            result['exit_code'] = 0
            path.write_text(json.dumps(receipt))
            oracle.capture_bytes(folder, name)
            log.write_bytes(log.read_bytes() + b'other trial\n')
            with self.assertRaises(ValueError):
                oracle.capture_bytes(folder, name)
            receipt = fake_receipt(folder, name)
            receipt['results']['other'] = receipt['results'].pop('combiner-1cycle-0')
            path.write_text(json.dumps(receipt))
            with self.assertRaises(ValueError):
                oracle.capture_bytes(folder, name)
