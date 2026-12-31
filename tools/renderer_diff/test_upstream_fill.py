"""Differential controls for full-RDRAM mismatch reporting."""

import random
import unittest

from upstream_fill import byte_differences


class ByteDifferencesTest(unittest.TestCase):
    def test_against_bytewise_reference(self):
        rng = random.Random(64)
        for size in (0, 1, 65535, 65536, 65537, 131075):
            expected = rng.randbytes(size)
            sparse = bytearray(expected)
            for i in {0, 65535, 65536, size - 1}:
                if 0 <= i < size:
                    sparse[i] ^= 1
            for actual in (expected, bytes(sparse), rng.randbytes(size)):
                reference = {"different_bytes": 0}
                for i, (e, a) in enumerate(zip(expected, actual, strict=True)):
                    if e != a:
                        if not reference["different_bytes"]:
                            reference.update(first_byte=i, expected=e, actual=a)
                        reference["different_bytes"] += 1
                self.assertEqual(byte_differences(expected, actual), reference)

    def test_last_byte_only(self):
        self.assertEqual(byte_differences(bytes(4 << 20), bytes((4 << 20) - 1) + b'\x80'),
                         dict(first_byte=(4 << 20) - 1, expected=0, actual=128, different_bytes=1))

    def test_reject_truncation(self):
        for left, right in ((b'', b'x'), (b'x', b'')):
            with self.assertRaises(ValueError):
                byte_differences(left, right)
