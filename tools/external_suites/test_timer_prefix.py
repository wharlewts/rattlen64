"""Synthetic controls for the cold timer replay reader."""

import struct
import unittest
import zlib

from timer_prefix import KEYS, parse

NONCE = b"12345678"


def block(count=92, value=1, duplicate=False, *, warm=False):
    checkpoint = int(count < 92)
    raw = struct.pack(
        ">III8s7I",
        0x4E363450,
        1,
        56 + count * 40,
        NONCE,
        int(warm),
        8388608,
        count,
        0,
        count + 1,
        checkpoint,
        0,
    )
    for i, (case, index) in enumerate(KEYS[:count], 1):
        seq = 1 if duplicate else i
        raw += struct.pack(">8I8s", seq, case, index, 0, 0, 0, value, 2, NONCE)
    raw += b"END!"
    raw += struct.pack(">I", zlib.crc32(raw))
    tag = b"N64C " if checkpoint else b"N64P "
    return b"".join(
        tag + raw[i : i + 32].hex().encode() + b"\n" for i in range(0, len(raw), 32)
    )


class TestPrefix(unittest.TestCase):
    def test_warm(self):
        marker = b"RATTLEN64_WARM_PRIMER steps=50\n"
        end = b"NEMU64_DONE reason=emux_exit steps=123 final_pc=0x0\n"
        log = block(1, warm=True) + block(warm=True) + end
        self.assertEqual(
            parse(marker + log, NONCE, False, False, warm=True), [(1, 2)] * 92
        )
        for data, warm in [
            (marker + log, False),
            (log, True),
            (marker + marker + log, True),
            (marker + block(1) + block() + end, True),
            (log, False),
        ]:
            with self.assertRaises(ValueError):
                parse(data, NONCE, False, False, warm=warm)

    def test_match(self):
        end = b"NEMU64_DONE reason=emux_exit steps=123 final_pc=0x0\n"
        expected = [(1, 2)] * 92
        self.assertEqual(parse(block() + end, NONCE, False, True), expected)
        log = b"RATTLEN64_PIPELINE enabled\n" + block(1) + block(9) + block() + end
        self.assertEqual(parse(log, NONCE, True, False), expected)

    def test_reject(self):
        end = b"NEMU64_DONE reason=emux_exit steps=123 final_pc=0x0\n"
        good = block(1) + block() + end
        for log in (
            good[:-55],
            good + end,
            good.replace(b"emux_exit", b"budget"),
            block(1, 2) + block() + end,
            block(1) + good,
            block() + end,
            block(1) + block(duplicate=True) + end,
            good.replace(b"454e4421", b"454e4420"),
        ):
            with self.assertRaises(ValueError):
                parse(log, NONCE, False, False)
        for nonce, pipeline, silent in (
            (b"87654321", False, False),
            (NONCE, True, False),
            (NONCE, False, True),
        ):
            with self.assertRaises(ValueError):
                parse(good, nonce, pipeline, silent)
