"""Check reference image validation using tiny generated PNG files."""
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from run_external_suites import decode_png_rgb


def chunk(name, data):
    return (struct.pack(">I", len(data)) + name + data +
            struct.pack(">I", zlib.crc32(name + data)))


def image(line, kind=2, interlace=0, palette=b""):
    header = struct.pack(">IIBBBBB", 2, 1, 8, kind, 0, 0, interlace)
    table = chunk(b"PLTE", palette) if palette else b""
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + table
            + chunk(b"IDAT", zlib.compress(line)) + chunk(b"IEND", b""))


class ReferenceImage(unittest.TestCase):
    def decode(self, data):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.png"
            path.write_bytes(data)
            return decode_png_rgb(str(path))

    def test_packed_channels(self):
        self.assertEqual(self.decode(image(b"\0abcdef")), (2, 1, b"abcdef"))
        self.assertEqual(self.decode(image(b"\0a!b?", kind=4)), (2, 1, b"aaabbb"))
        self.assertEqual(self.decode(image(b"\0\1\0", kind=3, palette=b"abcdef")),
                         (2, 1, b"defabc"))

    def test_reject_incomplete_and_invalid_references(self):
        valid = image(b"\0abcdef")
        for data in (valid[:-12], valid[:-1], valid[:-1] + b"\0", image(b"\0abcde"),
                     image(b"\0abcdefg"), image(b"\0abcdef", interlace=1),
                     image(b"\0\0\1", kind=3), image(b"\0\0\1", kind=3, palette=b"abc")):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.decode(data)
