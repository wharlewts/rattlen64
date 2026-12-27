"""XBUS depth ordering and half-open rectangle extents."""
import unittest

from scanout_boundaries import WIDTH, rectangles


class Geometry(unittest.TestCase):
    def test_overlap(self):
        data = rectangles()

        def pixel(x, y):
            i = 3*(WIDTH*y+x)
            return data[i:i+3].hex()

        self.assertEqual(pixel(72, 32), 'ff0000')
        self.assertEqual(pixel(232, 32), 'ffffff')
        self.assertEqual(pixel(72, 144), 'ffffff')
        self.assertEqual(pixel(88, 144), '000000')
        self.assertEqual(pixel(16, 31), '000000')
        self.assertEqual(pixel(16, 32), 'ff0000')
        self.assertEqual(pixel(144, 32), '000000')
        self.assertEqual(pixel(232, 224), '000000')
