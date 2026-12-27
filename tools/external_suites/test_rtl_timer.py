"""Synthetic observation controls for the optional GHDL experiment."""
import unittest

from rtl_timer import check, check_boot_count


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

    def test_boot_count(self):
        rows = ["0 0 00000000 00000000 '0' '0'"] * 86
        calibrated = rows.copy()
        for i in range(4, 11):
            value = 100 if i < 9 else 101
            rows[i] = f"0 0 {value:08X} 00000000 '0' '0'"
            calibrated[i] = rows[i].replace("0000006", "00F0006")
        check_boot_count(rows, calibrated)
        for edge in (4, 5, 10, 11, 12, 86):
            altered = calibrated.copy()
            altered[edge-1] = rows[edge-1] if 5 <= edge <= 11 else calibrated[4]
            with self.subTest(edge=edge), self.assertRaises(ValueError):
                check_boot_count(rows, altered)
        with self.assertRaises(ValueError):
            check_boot_count(rows, calibrated[:-1])
        rows[4] = calibrated[4] = ""
        with self.assertRaisesRegex(ValueError, "malformed baseline"):
            check_boot_count(rows, calibrated)
