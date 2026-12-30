"""Offline checks for next_alu64 oracle constants, decoder controls, and kernel pinning."""
import struct
import unittest
import zlib

import alu64
import check_alu64
import run


def make_block(corrupt_seq=None, fail_fast=False, nonce=42):
    control, first, counts = alu64.GROUP
    ids = [control, *range(first, first + len(counts) - 1)]
    keys = [(cid, i) for cid, n in zip(ids, counts, strict=True) for i in range(n)]
    n = len(keys)
    rows = []
    for seq, key in enumerate(keys, 1):
        word = alu64.EXPECTED[key]
        obs = word ^ 1 if seq == corrupt_seq else word
        flag = 1 if (fail_fast and seq == corrupt_seq) else 0
        rows.append((seq, *key, flag, word, obs, 0, 0, nonce))
    if fail_fast and corrupt_seq is not None:
        rows = rows[:corrupt_seq]
        n = len(rows)
    payload = struct.pack(">3IQ7I", 0x4E363450, 1, 56 + 40 * n, nonce, 0, 8 << 20, n, 0, n + 1, 0, 0)
    payload += b"".join(struct.pack(">8IQ", *r) for r in rows) + b"END!"
    return payload + struct.pack(">I", zlib.crc32(payload))


class Alu64Tests(unittest.TestCase):
    def test_inventory_and_constants(self):
        control, first, counts = alu64.GROUP
        self.assertEqual((control, first, sum(counts)), (4099, 4000, 127))
        self.assertEqual(alu64.WORDS[4099], [0x414C3634])
        self.assertEqual(alu64.CHECKPOINTS, (63,))
        keys = [(cid, i) for cid, n in zip([control, *range(first, first + len(counts) - 1)], counts) for i in range(n)]
        self.assertEqual(list(alu64.EXPECTED), keys)
        # Overflow traps (4009): ExcCode=12 (0x30) + count=1 + epc_ok=0x100, sentinel preserved.
        self.assertEqual(alu64.WORDS[4009][0], 0x00000131)
        self.assertEqual(alu64.WORDS[4009][4], 0x80000131)
        self.assertEqual(alu64.WORDS[4009][1::2], [0x5ABE1234] * 6)
        # DIV by zero: +5/0 -> LO=-1, HI=5; -5/0 -> LO=+1, HI=-5.
        self.assertEqual(alu64.WORDS[4005][-4:], [0xFFFFFFFF, 5, 1, 0xFFFFFFFB])

    def test_negative_controls(self):
        rows = run.decode_block("next_alu64", 42, make_block(), 0)
        self.assertEqual(len(rows), 127)
        with self.assertRaises(ValueError):
            run.decode_block("next_alu64", 42, make_block(corrupt_seq=127), 0)
        with self.assertRaises(run.FailedObservation):
            run.decode_block("next_alu64", 42, make_block(corrupt_seq=12, fail_fast=True), 0)
        with self.assertRaises(ValueError):
            run.decode_block("next_alu64", 43, make_block(nonce=42), 0)

    def test_kernel_checker_rejects_mutations(self):
        base = check_alu64.BASE
        end = base + len(check_alu64.KERNEL)
        symbols = f"{base:08x} <probe_alu64>:\n{end:08x} <probe_alu64_end>:\n"
        offset = 0x1000 + base - 0x80000400
        image = bytearray(offset) + bytearray(check_alu64.KERNEL)
        self.assertEqual(check_alu64.check_image(symbols, bytes(image)), base)
        for pos in (0, 4, len(check_alu64.KERNEL) // 2 & ~3, len(check_alu64.KERNEL) - 4):
            image[offset + pos + 3] ^= 1
            with self.assertRaises(ValueError):
                check_alu64.check_image(symbols, bytes(image))
            image[offset + pos + 3] ^= 1
        with self.assertRaises(ValueError):
            check_alu64.check_image(f"{base:08x} <probe_alu64>:\n{end - 4:08x} <probe_alu64_end>:\n", bytes(image))
