"""Synthetic controls requiring neither guest binary nor archived captures."""
import unittest

import check


class VNullChecks(unittest.TestCase):
    def test_after_delay(self):
        # First six 64-bit compares succeed. Compare 7 branches on ACC_LO[0..3].
        prefix = [f"compare 5 {i} 0 0 0 0" for i in range(1, 7)]
        stored = [0xFFDC, 0xBB98, 0x7754, 0x3310, 0xEECC, 0xAA88, 0x6644, 0x2200]
        value = 0xFFDCBB9877543310
        pc = 0x8001249C
        branch = f"compare 5 7 {pc} {0x8001CD68} {value} 0"
        target = f"target 5 9 {0x8001256C}"
        end, failure = check.cpu_checks(iter(prefix + [branch, target]), 4, stored, 0)
        self.assertEqual((end, failure), (9, (7, pc, 0x8001CD88, value, 0)))
        for tail in ([branch], [branch, f"target 5 9 {pc + 8}"],
                     [branch.replace(str(value), "1"), target],
                     [branch.replace(str(0x8001CD68), "0"), target]):
            with self.assertRaises(ValueError):
                check.cpu_checks(iter(prefix + tail), 4, stored, 0)

    def test_lane_checks(self):
        low = [0xFFDC, 0xBB98, 0x7754, 0x3310, 0xEECC, 0xAA88, 0x6644, 0x2200]
        phase = [[4, 40, 9, i, 63, v, 0x11 + i * 0x2222, 0, 0, v, v, 0, 0, 0]
                 for i, v in enumerate(low)]

        def read():
            lines = ("lane " + " ".join(map(str, lane)) for lane in phase)
            return check.lane_phase(lines, 4, 40, low, 8)

        self.assertEqual(read(), (9, low))
        for col in range(14):
            phase[7][col] ^= 1
            with self.assertRaises(ValueError):
                read()
            phase[7][col] ^= 1


if __name__ == "__main__":
    unittest.main()
