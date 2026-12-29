"""Synthetic source-policy fixtures. Tests use an isolated temporary Git index."""
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check


class SourcePolicy(unittest.TestCase):
    def test_byte_orders_and_boundary(self):
        for signature in ('80371240', '37804012', '40123780', '12408037'):
            with self.subTest(signature=signature):
                data = bytes.fromhex(signature)
                self.assertEqual(check.inspect_blob(io.BytesIO(data), len(data), False), 'cartridge header')
        # A valid UTF-8 sequence containing the header, spanning two chunks.
        data = b' ' * 65534 + bytes.fromhex('c280371240')
        data.decode('utf-8')
        self.assertEqual(check.inspect_blob(io.BytesIO(data), len(data), False), 'cartridge header')

    def test_disguised_artifacts(self):
        for data in (b'M64\x1a', b'M64+SAVE', b'N64S', b'PK\x03\x04', b'!<arch>\n',
                     b' '*257+b'ustar', b'GIF89a', b'\x1f\x8b', b'\x00', b'\xff', b'tail\xc2',
                     b'<image href="data:image/png;' b'base64,AAAA"/>',
                     b'version https://git-lfs.github.com/spec/v1\n'):
            with self.subTest(data=data[:16]):
                self.assertIsNotNone(check.inspect_blob(io.BytesIO(data), len(data), False))

    def test_paths(self):
        for name in (b'.z64', b'x.n64', b'x.V64', b'copy.ROM.txt', b'x.st0', b'x.state4',
                     b'x.mpK', b'x.SRA', b'x.fla', b'x.eep', b'x.sav', b'x.M64', b'x.m64p',
                     b'x.tar.gz', b'x.tgz', b'x.7z', b'x.zip', b'x.xz', b'x.png', b'x.jpg'):
            with self.subTest(name=name):
                self.assertRegex(name, check.FORBIDDEN)

    def test_text_and_logo(self):
        for data in (b'', b'\t# source\r\n', 'λ'.encode(), b'<svg><text>test</text></svg>'):
            self.assertIsNone(check.inspect_blob(io.BytesIO(data), len(data), False))
        logo = (Path(__file__).resolve().parents[2]/os.fsdecode(check.LOGO)).read_bytes()
        self.assertIsNone(check.inspect_blob(io.BytesIO(logo), len(logo), True))
        self.assertIsNotNone(check.inspect_blob(io.BytesIO(logo), len(logo), False))
        self.assertIsNotNone(check.inspect_blob(io.BytesIO(logo+b'x'), len(logo)+1, True))

    def test_index_and_tree(self):
        # Avoid inheriting the caller's repository or alternate index in hooks.
        env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, env, clear=True):
            root = Path(tmp)
            subprocess.run(check.git(root, 'init', '-q'), check=True)
            (root/'safe.txt').write_bytes(b'plain text')
            subprocess.run(check.git(root, 'add', '-f', 'safe.txt'), check=True)
            tree = subprocess.check_output(check.git(root, 'write-tree')).decode().strip()
            (root/'safe.txt').write_bytes(b'M64+SAVE')
            (root/'bad\nname.Z64').write_bytes(b'plain text')
            (root/'link').symlink_to('safe.txt')
            (root/'ignored.txt').write_bytes(b'\x00')
            subprocess.run(check.git(root, 'add', '-f', 'safe.txt', 'bad\nname.Z64', 'link'), check=True)
            (root/'safe.txt').write_bytes(b'clean working file')
            count, failures = check.check(root)
            self.assertEqual(count, 3)
            self.assertEqual({path for path, _ in failures}, {'safe.txt', 'bad\nname.Z64', 'link'})
            self.assertEqual(check.check(root, tree), (1, []))


if __name__ == '__main__':
    unittest.main()
