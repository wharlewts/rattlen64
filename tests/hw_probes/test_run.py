"""Host-only decoder regressions. No ROM or Rattle toolchain required."""
import struct
import unittest
import zlib

from run import check_repeat, decode


def session(change=None):
    keys = [(1080, 0)] + [(cid, i) for cid, n in enumerate((3, 16, 4, 9), 1008) for i in range(n)]
    rows = [[seq, cid, i, 0, 0, 0, 0, 0, 42] for seq, (cid, i) in enumerate(keys, 1)]
    rows[0][4:6] = [0x21, 0x21]
    if change:
        change(rows)
    body = b"".join(struct.pack(">8IQ", *row) for row in rows)
    block = struct.pack(">3IQ7I", 0x4E363450, 1, len(body)+56, 42, 0, 8 << 20,
                        len(rows), 0, len(rows)+1, 0, 0) + body + b"END!"
    block += struct.pack(">I", zlib.crc32(block))
    lines = [b"N64P " + block[i:i+32].hex().encode() for i in range(0, len(block), 32)]
    return b"\n".join(lines) + b"\nNEMU64_DONE reason=emux_exit steps=100 final_pc=0\n"


class DecoderTests(unittest.TestCase):
    def test_repeat_rejects_corrupt_crc_or_guard(self):
        check_repeat(0, 0xE66D04D8, 0x018F0F00)
        with self.assertRaises(ValueError):
            check_repeat(0, 0xE66D04D9, 0x018F0F00)
        with self.assertRaises(ValueError):
            check_repeat(0, 0xE66D04D8, 0x008F0F00)

    def test_complete(self):
        steps, rows = decode("next_ch", 42, session())
        self.assertEqual((steps, len(rows)), (100, 33))

    def test_corrupt_sessions(self):
        good = session()
        for log in (good + good, good.replace(b"emux_exit", b"budget"),
                    good.replace(b"4e363450", b"4e363451", 1), good[:-60]):
            with self.assertRaises(ValueError):
                decode("next_ch", 42, log)
        with self.assertRaises(ValueError):
            decode("next_ch", 43, good)

    def test_reject_even_with_correct_crc(self):
        for change in (lambda r: r.pop(), lambda r: r[1].__setitem__(0, 1),
                       lambda r: r[-1].__setitem__(8, 41),
                       lambda r: r[0].__setitem__(slice(4, 6), [0, 0]),
                       lambda r: r[2].__setitem__(3, 1)):
            with self.assertRaises(ValueError):
                decode("next_ch", 42, session(change))
