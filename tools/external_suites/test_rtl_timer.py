"""Synthetic observation controls for the optional GHDL experiment."""
import unittest

from rtl_timer import check


class RTLProbe(unittest.TestCase):
    def test_observations(self):
        # One entry per enabled edge. Only the designated observations
        # are compared, so unrelated edges contain placeholders.
        rows = ["ROW 0 0 00000000 00000000 '0' '0'"] * 86
        rows[15] = "ROW 0 0 00000000 00000000 '1' '1'"
        rows[19] = "ROW 9 100 00000064 00000000 '1' '0'"
        rows[20] = "ROW 0 0 00000064 00000000 '1' '1'"
        rows[21] = "ROW 11 0 00000064 00000000 '0' '0'"
        for first, last in [(39, 43), (50, 53), (82, 86)]:
            for edge in range(first, last + 1):
                rows[edge-1] = rows[15]
        self.assertEqual(len(check("\n".join(rows))), 86)
        with self.assertRaises(ValueError):
            check("\n".join(rows[:-1]))
        for edge in (15, 16, 20, 21, 22, 29, 39, 49, 50, 61, 71, 82):
            bad = rows.copy()
            bad[edge-1] = bad[edge-1][:-2] + ("0'" if bad[edge-1].endswith("1'") else "1'")
            with self.subTest(edge=edge), self.assertRaises(ValueError):
                check("\n".join(bad))
