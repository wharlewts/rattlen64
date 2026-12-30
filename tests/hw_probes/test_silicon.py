"""Offline checks for next_silicon oracle constants, decoder controls, and kernel pinning."""
import struct
import unittest
import zlib

import check_silicon
import run
import silicon


def make_block(corrupt_seq=None, fail_fast=False, nonce=42):
    control, first, counts = silicon.GROUP
    ids = [control, *range(first, first + len(counts) - 1)]
    keys = [(cid, i) for cid, n in zip(ids, counts, strict=True) for i in range(n)]
    n = len(keys)
    rows = []
    for seq, key in enumerate(keys, 1):
        word = silicon.EXPECTED[key]
        obs = word ^ 1 if seq == corrupt_seq else word
        flag = 1 if (fail_fast and seq == corrupt_seq) else 0
        rows.append((seq, *key, flag, word, obs, 0, 0, nonce))
    if fail_fast and corrupt_seq is not None:
        rows = rows[:corrupt_seq]
        n = len(rows)
    payload = struct.pack(">3IQ7I", 0x4E363450, 1, 56 + 40 * n, nonce, 0, 8 << 20, n, 0, n + 1, 0, 0)
    payload += b"".join(struct.pack(">8IQ", *r) for r in rows) + b"END!"
    return payload + struct.pack(">I", zlib.crc32(payload))


class SiliconTests(unittest.TestCase):
    def test_inventory_and_constants(self):
        control, first, counts = silicon.GROUP
        self.assertEqual((control, first, sum(counts)), (4499, 4400, 101))
        self.assertEqual(silicon.WORDS[4499], [0x53493031])
        self.assertEqual(silicon.WORDS[4402], [])
        self.assertEqual(silicon.CHECKPOINTS, (51,))
        keys = [(cid, i) for cid, n in zip([control, *range(first, first + len(counts) - 1)], counts) for i in range(n)]
        self.assertEqual(list(silicon.EXPECTED), keys)
        # RSP BDS (4403), read-only COP0 (4404), undef SPECIAL (4405), SI PIF ROM lockout (4406), PI_RD_LEN (4407).
        self.assertEqual(silicon.WORDS[4403], [0, 0x3333, 2, 0xBC, 0, 2, 0x140, 0])
        self.assertEqual(silicon.WORDS[4404], [0, 0, 0, 0])
        self.assertEqual(silicon.WORDS[4405], [0x043B2A19] * 6)
        self.assertEqual(silicon.WORDS[4406][4:], [0, 0, 0, 0])
        self.assertEqual(silicon.WORDS[4407], [0x00245108, 0x13E00002, 0x00245108, 0x13E00002, 0x00245108, 0x13E00008])
        # Config ($16) 4-bit EP writable mask (4411) without BE=0 endian flip.
        self.assertEqual(silicon.WORDS[4411], [0x7006E463, 0x7F06E46B, 0x7C06E463, 0x7006E463])

    def test_negative_controls(self):
        rows = run.decode_block("next_silicon", 42, make_block(), 0)
        self.assertEqual(len(rows), 101)
        with self.assertRaises(ValueError):
            run.decode_block("next_silicon", 42, make_block(corrupt_seq=101), 0)
        with self.assertRaises(run.FailedObservation):
            run.decode_block("next_silicon", 42, make_block(corrupt_seq=20, fail_fast=True), 0)
        with self.assertRaises(ValueError):
            run.decode_block("next_silicon", 43, make_block(nonce=42), 0)

    def test_kernel_checker_rejects_mutations(self):
        base = check_silicon.BASE
        end = base + len(check_silicon.KERNEL)
        symbols = f"{base:08x} <probe_silicon>:\n{end:08x} <probe_silicon_end>:\n"
        offset = 0x1000 + base - 0x80000400
        image = bytearray(offset) + bytearray(check_silicon.KERNEL)
        self.assertEqual(check_silicon.check_image(symbols, bytes(image)), base)
        for pos in (0, 4, len(check_silicon.KERNEL) // 2 & ~3, len(check_silicon.KERNEL) - 4):
            image[offset + pos + 3] ^= 1
            with self.assertRaises(ValueError):
                check_silicon.check_image(symbols, bytes(image))
            image[offset + pos + 3] ^= 1
        with self.assertRaises(ValueError):
            check_silicon.check_image(f"{base:08x} <probe_silicon>:\n{end - 4:08x} <probe_silicon_end>:\n", bytes(image))
