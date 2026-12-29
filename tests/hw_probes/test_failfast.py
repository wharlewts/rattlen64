"""Only a complete, authentic prefix ending with a mismatch is diagnostic."""
import struct
import unittest
import zlib

import run


def capture(count, fail=True, checkpoint=False, corrupt=None):
    group = "next_ai"
    control, first, counts = run.GROUPS[group]
    keys = [(c, i) for c, n in zip([control, *range(first, first+len(counts)-1)], counts, strict=True) for i in range(n)]
    rows = []
    for seq, key in enumerate(keys[:count], 1):
        word = run.EXPECTED[key]
        flag = int(fail and seq == count)
        rows.append([seq, *key, flag, word, word ^ flag, 0, 0, 42])
    if corrupt:
        corrupt(rows)

    def emit(n, cp):
        data = struct.pack(">3IQ7I", 0x4E363450, 1, 56+40*n, 42, 0, 8 << 20, n, 0, n+1, cp, 0)
        data += b"".join(struct.pack(">8IQ", *r) for r in rows[:n]) + b"END!"
        data += struct.pack(">I", zlib.crc32(data))
        label = b"N64C " if cp else b"N64P "
        return b"".join(label + data[i:i+32].hex().encode() + b"\n" for i in range(0, len(data), 32))

    return ((emit(7, 1) if checkpoint else b"") + emit(count, 0)
            + b"NEMU64_DONE reason=emux_exit steps=100 final_pc=0\n")


class FailFastTests(unittest.TestCase):
    def test_boundary(self):
        for count in (1, 6, 7, 8, 11):
            with self.subTest(count=count), self.assertRaises(run.FailedObservation) as error:
                run.decode("next_ai", 42, capture(count, checkpoint=count > 7), silent=False)
            self.assertEqual(error.exception.sequence, count)
            self.assertEqual(error.exception.expected ^ error.exception.observed, 1)

    def test_no_false_diagnostic(self):
        for log in (capture(5, False), capture(7, checkpoint=True), capture(8),
                    capture(4, corrupt=lambda r: r[-1].__setitem__(8, 0)),
                    capture(5, corrupt=lambda r: r[-1].__setitem__(6, 2)),
                    capture(5, corrupt=lambda r: r[0].__setitem__(0, 3)),
                    capture(3).replace(b"454e4421", b"454e4420")):
            with self.assertRaises(ValueError) as error:
                run.decode("next_ai", 42, log, silent=False)
            self.assertNotIsInstance(error.exception, run.FailedObservation)
