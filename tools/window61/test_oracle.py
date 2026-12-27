"""Independent small-format enumeration and full-width known answers."""

import unittest
from itertools import product

from oracle import DOUBLE, SINGLE, Format

# Magnitudes for a 1/3/2 layout in minimum-subnormal units, followed by
# the next binade endpoint used only for overflow rounding.
GRID = (
    0,
    1,
    2,
    3,
    4,
    5,
    6,
    7,
    8,
    10,
    12,
    14,
    16,
    20,
    24,
    28,
    32,
    40,
    48,
    56,
    64,
    80,
    96,
    112,
    128,
    160,
    192,
    224,
    256,
)


def enumerate_round(a, b, sub, rm, fs):
    b ^= 32 if sub else 0
    x = GRID[a & 31] * (-1 if a & 32 else 1)
    y = GRID[b & 31] * (-1 if b & 32 else 1)
    z = x + y
    if z == 0:
        if (a, b) == (32, 32):
            return 32, 0
        return (32 if (a, b) != (0, 0) and rm == 3 else 0), 0
    sign = 32 if z < 0 else 0
    outward = (z > 0 and rm == 2) or (z < 0 and rm == 3)
    n = abs(z)
    if n < 4:
        bits = (4 if outward else 0) if fs else n
        return sign | bits, (0 if min(abs(x), abs(y)) == 0 else 0x3000)
    if n >= 256:
        return sign | (28 if outward or rm == 0 else 27), 0x5000
    if rm == 0:
        k = min(range(len(GRID)), key=lambda i: (abs(n - GRID[i]), i % 2))
    elif outward:
        k = next(i for i, v in enumerate(GRID) if v >= n)
    else:
        k = max(i for i, v in enumerate(GRID) if v <= n)
    if k == 28:
        return sign | k, 0x5000
    return sign | k, (0 if GRID[k] == n else 0x1000)


class TestArithmetic(unittest.TestCase):
    def test_entire_toy_lattice(self):
        toy = Format(6, 2)
        finite = [x for x in range(64) if x % 32 < 28]
        cases = product(finite, finite, [False, True], range(4), [False, True])
        for args in cases:
            self.assertEqual(toy.evaluate(*args), enumerate_round(*args), args)

    def test_single_boundaries(self):
        f = SINGLE.evaluate
        self.assertEqual(f(0x7F7FFFFF, 1, False, 0, False), (0x7F7FFFFF, 0x1000))
        self.assertEqual(f(0x7F7FFFFF, 1, False, 2, False), (0x7F800000, 0x5000))
        self.assertEqual(f(0x800000, 0x7FFFFF, True, 0, False), (1, 0x3000))
        self.assertEqual(f(1, 0, False, 0, False), (1, 0))
        self.assertEqual(f(0x80000000, 0, True, 0, True), (0x80000000, 0))

    def test_double_boundaries(self):
        f = DOUBLE.evaluate
        self.assertEqual(
            f(0x3FF0000000000001, 0x3FF0000000000000, True, 0, False),
            (0x3CB0000000000000, 0),
        )
        self.assertEqual(f(1, 2, True, 3, True), (0x8010000000000000, 0x3000))
        self.assertEqual(
            f(0x3FFFFFFFFFFFFFFF, 0x3CA0000000000000, False, 0, False),
            (0x4000000000000000, 0x1000),
        )

    def test_domain_checks(self):
        for fmt in SINGLE, DOUBLE:
            for invalid in (
                -1,
                fmt.infinity,
                fmt.sign + fmt.infinity + 1,
                fmt.sign * 2,
            ):
                with self.assertRaises(ValueError):
                    fmt.evaluate(invalid, 0, False, 0, False)
            with self.assertRaises(ValueError):
                fmt.evaluate(0, 0, True, 4, False)
