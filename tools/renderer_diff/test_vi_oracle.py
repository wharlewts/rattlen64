"""Failure controls for VI capture. No renderer or Vulkan driver required."""

import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import sys
from unittest.mock import patch
import unittest

from vi_capture import private_env
import vi_oracle as vi


class VIInputs(unittest.TestCase):
    def test_bind_import_graph(self):
        # Isolate imports from unittest discovery, which also loads unrelated tools.
        script = """
import json, sys
from pathlib import Path
import vi_capture
base = Path(vi_capture.HERE).parent
print(json.dumps([str(p.relative_to(base)) for module in list(sys.modules.values())
                  if (raw := getattr(module, '__file__', None))
                  and (p := Path(raw).resolve()).is_relative_to(base)]))
"""
        modules = json.loads(subprocess.check_output([sys.executable, '-B', '-c', script], cwd=vi.HERE))
        keys = set(vi.tool_hashes())
        for name in modules:
            self.assertIn(name, keys)
        self.assertIn('renderer_diff/vi_export.hpp', keys)

    def test_inventory_scope(self):
        names = vi.inventory()['vi']
        self.assertEqual(len(names), len(vi.CONTROLS))
        for index, suite in enumerate(names):
            vi.check_request(suite, 1)
            if index < 20:
                vi.check_request(suite, 33)
            else:
                with self.assertRaises(ValueError):
                    vi.check_request(suite, 2)
        for count in (True, 0, -1, 34, 1.0, '1'):
            with self.assertRaises(ValueError):
                vi.check_request(names[0], count)
        with self.assertRaises(ValueError):
            vi.check_request('aa-none-*', 1)

    def test_mt_sequence_includes_full_reference_hidden_capacity(self):
        # Raw upstream captures, including the inaccessible reference tail.
        rng = vi.generator()
        events = []
        for field, ram, hidden in (
                (0, 'c82fb940d85c4e284e36cc3c247e0b54e2910eb524f30cf9dbe3fe7eb9ad32e7',
                 '0b7b82d8af71e60d76477d2a7049ac102d56eb5e496d1726a9021d0cc83aa329'),
                (1, 'fb98505af4fdcad3a0b4200c03feebb05038f238080711e106df9672a13b2259',
                 '5a62f95b067f3263ced7231e50644680adb898f42db7eeab9dc77a04b2a22c83')):
            data, w, h, phase = vi.dual_inputs(19, field, rng, events)
            self.assertEqual((w, h, phase), (640, 480, field))
            self.assertEqual(hashlib.sha256(data['angrylion.ram']).hexdigest(), ram)
            self.assertEqual(hashlib.sha256(data['angrylion.hidden']).hexdigest(), hidden)
            self.assertEqual(data['parallel.hidden'], data['angrylion.hidden'][:2097152])
        self.assertEqual(events, ['reg 4 0', 'reg 4 1'])

    def test_pal_draws_and_blank(self):
        events = []
        self.assertEqual(vi.dual_inputs(18, 0, vi.generator(), events)[1:], (640, 288, 0))
        self.assertEqual(events, ['reg 4 0', 'reg 12 195888887', 'reg 13 122818260',
                                  'reg 9 29950626', 'reg 10 40829396'])
        self.assertEqual(vi.dual_inputs(2, 0, vi.generator(), [])[1:], (0, 0, 0))

    def test_analytic_shape_and_ramp(self):
        for suite, dims in zip(vi.inventory()['vi'][20:], [(640, 240), (1280, 480), (621, 217), (1242, 434)]):
            inputs, w, h, phase = vi.analytic_inputs(suite, [])
            self.assertIsNone(phase)
            self.assertEqual((w, h), dims)
            self.assertEqual(len(inputs['analytic.rgba']), w * h * 4)
        self.assertEqual(hashlib.sha256(inputs['analytic.rgba']).hexdigest(),
                         'f3498bf266b856a929a900155fea77c2f14fc3037b3badb7fc9d5d78add3a4ac')

    def test_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with self.assertRaises(ValueError):
                private_env(out, out / 'other.so')
            library = out / 'libvulkan_lvp.so'
            library.touch()
            env = private_env(out, library)
            self.assertEqual(env['HOME'], tmp)
            self.assertEqual(env['VK_ICD_FILENAMES'], env['VK_DRIVER_FILES'])
            self.assertEqual(env['XDG_CACHE_HOME'], env['GRANITE_DEFAULT_CACHE_DIRECTORY'])
            self.assertEqual(json.loads((out / 'lvp.json').read_text())['ICD']['library_path'], str(library))


class VICapture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.folder = self.out / 'fields'
        self.folder.mkdir()
        self.suite = 'per-scanline-xh-crop'
        for key in ('vi.cpp', 'vi_utils.hpp', 'vi_export.hpp', 'vi-conformance', 'commands.log', 'lvp.json'):
            (self.out / key).touch()
        (self.out / 'capture.log').write_text(f'[INFO]: Using Vulkan GPU: llvmpipe (CPU)\n'
                                              f'[INFO]: Running suite: {self.suite}\n[INFO]: ====== PASSED ======\n')
        (self.out / 'suites.log').write_text(''.join(f'[INFO]: Suite: {s}\n' for s in vi.inventory()['vi']))
        events = vi.registers(22)
        inputs, _, _, _ = vi.analytic_inputs(self.suite, events)
        events.extend(['field 0', 'image 0.analytic 621 217', 'image 0.parallel 621 217'])
        (self.folder / 'events.txt').write_text('\n'.join(events) + '\n')
        for name, content in inputs.items():
            (self.folder / ('0.' + name)).write_bytes(content)
        (self.folder / '0.parallel.rgba').write_bytes(inputs['analytic.rgba'])

    def validate(self):
        return vi.validate(self.out, self.suite, 1)

    def test_analytic_is_never_dual(self):
        result = self.validate()
        self.assertTrue(result['fields'][0]['rgba_equal'])
        self.assertNotIn('dual_nonempty_raw_equal', result['fields'][0])
        with self.assertRaisesRegex(ValueError, 'analytic'):
            vi.require_raw(result)

    def test_wrong_inputs_even_if_images_match(self):
        for key in ('0.parallel.ram', '0.parallel.hidden', '0.analytic.rgba', '0.parallel.rgba', 'events.txt'):
            path = self.folder / key
            saved = path.read_bytes()
            path.write_bytes(saved[:-1] + bytes([saved[-1] ^ 2]))
            if key == '0.parallel.rgba':
                self.assertEqual(self.validate()['fields'][0]['alpha_differences'], 1)
                path.write_bytes(bytes([saved[0] ^ 1]) + saved[1:])
            with self.assertRaises(ValueError):
                self.validate()
            path.write_bytes(saved)

    def test_changed_crop_or_field_order(self):
        events = self.folder / 'events.txt'
        saved = events.read_text()
        for token, change in [('crop 9', 'crop 8'), ('field 0', 'field 1'), ('621 217', '217 621')]:
            events.write_text(saved.replace(token, change))
            with self.assertRaisesRegex(ValueError, 'boundary'):
                self.validate()

    def test_unknown_files_and_software_identity(self):
        unexpected = self.folder / '1.parallel.ram'
        unexpected.touch()
        with self.assertRaisesRegex(ValueError, 'unexpected'):
            self.validate()
        unexpected.unlink()
        log = self.out / 'capture.log'
        log.write_text(log.read_text().replace('llvmpipe', 'other'))
        with self.assertRaisesRegex(ValueError, 'software'):
            self.validate()

    def test_pinned_dual_receipt_rejects_shared_changes(self):
        for child in self.folder.iterdir():
            child.unlink()
        self.suite = 'aa-none-serrate'
        log = self.out / 'capture.log'
        log.write_text(log.read_text().replace('per-scanline-xh-crop', self.suite))
        events = vi.registers(19)
        inputs, _, _, _ = vi.dual_inputs(19, 0, vi.generator(), events)
        for key, data in inputs.items():
            (self.folder / ('0.' + key)).write_bytes(data)
        transcript = self.folder / 'events.txt'
        events.extend(['field 0', 'image 0.angrylion 640 480', 'image 0.parallel 640 480'])
        transcript.write_text('\n'.join(events) + '\n')
        images = [self.folder / ('0.' + renderer + '.rgba') for renderer in ('angrylion', 'parallel')]
        for image in images:
            image.write_bytes(b'RGB!' * (640 * 480))
        observed = self.validate()
        observed['upstream'] = {
            'vi_conformance.cpp': '6c86eb5fcc8b8f45819265cd867629569ebd9920c0f4309999bd18656d70e249',
            'conformance_utils.hpp': 'd46fa90ed1a8e3b18fb57ddcc3ccd4b9ae2490558d477d5a0f8ed2eade2dc02d'}
        observed.update(command=['vi-conformance', '--suite', self.suite, '--range', '0', '0'],
                        driver='1' * 64, utc='2026-12-31T00:00:00+00:00',
                        libraries={key: '2' * 64 for key in ('libalp-core.a', 'librdp-utils.a',
                                                             'parallel-rdp/libparallel-rdp.a')})
        receipt = self.out / 'receipt.json'
        receipt.write_text(json.dumps(observed))
        digest = vi.fingerprint(receipt)
        vi.require_raw(vi.verify(self.out, digest))
        local = self.out / 'tools'
        for key in observed['tools']:
            dest = local / key
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((vi.HERE.parent / key).read_bytes())
        with patch.object(vi, 'HERE', local / 'renderer_diff'):
            vi.verify(self.out, digest)
            with (vi.HERE / 'hidden_capture.py').open('ab') as helper:
                helper.write(b'\n# changed helper\n')
            with self.assertRaisesRegex(ValueError, 'differs for tools'):
                vi.verify(self.out, digest)
        with self.assertRaisesRegex(ValueError, 'digest'):
            vi.verify(self.out, '0' * 64)
        receipt.write_text(json.dumps(dict(observed, libraries={})))
        with self.assertRaisesRegex(ValueError, 'build identities'):
            vi.verify(self.out, vi.fingerprint(receipt))
        receipt.write_text(json.dumps(observed))
        for image in images:
            image.write_bytes(image.read_bytes()[:-1] + b'?')
        with self.assertRaisesRegex(ValueError, 'files'):
            vi.verify(self.out, digest)
        transcript.write_text(transcript.read_text().replace('reg 4 0', 'reg 4 1'))
        with self.assertRaisesRegex(ValueError, 'phase'):
            self.validate()

    def test_raw_requirement(self):
        row = vi.compare_images(b'\x01\x02\x03\x00', b'\x01\x02\x03\xff', 1, 1)
        self.assertTrue(row['rgb_equal'])
        self.assertFalse(row['rgba_equal'])
        with self.assertRaisesRegex(ValueError, 'length'):
            vi.compare_images(b'', b'', 1, 1)
        with self.assertRaisesRegex(ValueError, 'unequal'):
            vi.require_raw(dict(reference='angrylion', fields=[dict(field=0, dual_nonempty_raw_equal=False)]))
