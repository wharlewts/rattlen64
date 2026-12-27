"""Small hand-calculated controls for the VI pattern reference."""
import unittest

from coverage_patterns import differences, reference, shifted


class CoveragePatterns(unittest.TestCase):
    def test_single_outlier_and_two_full_neighbors(self):
        # Full taps are two columns away on this scanline.
        frame = bytearray(5 * 4)
        frame[0:4] = bytes((255, 0, 91, 224))
        frame[8:12] = bytes((31, 224, 91, 0))
        frame[16:20] = bytes((255, 0, 91, 223))
        self.assertEqual(reference(frame, 5, 1)[8:12], frame[8:12])
        frame[19] = 224
        self.assertEqual(reference(frame, 5, 1)[8:12], bytes((227, 28, 91, 0)))

    def test_two_diagonal_neighbors_and_row_boundary(self):
        frame = bytearray(3 * 3 * 4)
        frame[8:12] = bytes((240, 0, 0, 255))
        frame[24:28] = bytes((240, 0, 0, 255))
        result = reference(frame, 3, 3)
        self.assertEqual(result[0], 0)
        self.assertEqual(result[16], 210)
        self.assertEqual(result[3::4], frame[3::4])

        # At (0,1), subtracting two without clipping would hit (2,0)
        # and complement the legitimate full tap at (2,1).
        wide = bytearray(4 * 2 * 4)
        wide[8:12] = wide[24:28] = bytes((240, 0, 0, 255))
        self.assertEqual(reference(wide, 4, 2)[16], 0)

    def test_phase_control_detects_both_directions(self):
        frame = bytes((255, 0, 16, 224, 0, 255, 16, 255))
        moved = shifted(frame, 1)
        self.assertEqual(moved[:4], bytes((247, 8, 16, 224)))
        self.assertEqual(moved[4:], frame[4:])
        self.assertEqual(differences(frame, moved), 1)
        self.assertEqual(reference(frame, 1, 2), frame)
        with self.assertRaises(ValueError):
            reference(frame, 2, 2)
        with self.assertRaises(ValueError):
            differences(moved, frame[:-1])
