"""Check signed channel measurements and boundary handling."""
import unittest
from coverage_control import residuals


class Residuals(unittest.TestCase):
    def test_neighbor_direction(self):
        # Red increases downwards. The reference moves the top sample
        # toward its lower neighbor and the bottom one toward its upper.
        frame = bytes([0, 0, 0, 255, 128, 0, 0, 31])
        ref = bytes([1, 0, 0, 127, 0, 0])
        result = residuals(frame, ref, 1, 2)
        self.assertEqual(result["mismatched_pixels"], 2)
        self.assertEqual(result["rows"], {0: 1, 1: 1})
        self.assertEqual(result["coverage"], {7: 1, 0: 1})
        self.assertEqual(result["channel_changes"], {1: 1, -1: 1})
        self.assertEqual(result["toward_neighbor"], dict(up=1, down=1, left=0, right=0))

    def test_channel_and_pixel_counts_differ(self):
        result = residuals(bytes(4), bytes([1, 2, 3]), 1, 1)
        self.assertEqual(result["mismatched_pixels"], 1)
        self.assertEqual(sum(result["channel_changes"].values()), 3)
        self.assertFalse(any(result["toward_neighbor"].values()))
        with self.assertRaises(ValueError):
            residuals(bytes(3), bytes(3), 1, 1)
