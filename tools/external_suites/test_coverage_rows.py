"""A three-row step separates parity, half scale, and zero-phase sampling."""
import unittest

from coverage_rows import field


class FieldTests(unittest.TestCase):
    frame = bytes.fromhex('000000ff bba600ff ffffffff')

    def test_unit(self):
        self.assertEqual(field(self.frame, 1, 3, 0, 1024), bytes.fromhex('000000 ffffff'))
        self.assertEqual(field(self.frame, 1, 3, 1, 1024), bytes.fromhex('bba600'))

    def test_half(self):
        self.assertEqual(field(self.frame, 1, 3, 0, 512), bytes.fromhex('000000 bba600'))
        self.assertEqual(field(self.frame, 1, 3, 1, 512), bytes.fromhex('5e5300'))

    def test_bottom(self):
        self.assertEqual(field(self.frame, 1, 3, 0, 1536), bytes.fromhex('000000 ffffff'))
        with self.assertRaises(ValueError):
            field(self.frame, 1, 3, 2, 1024)
