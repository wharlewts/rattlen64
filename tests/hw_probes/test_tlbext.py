"""Offline checks for next_tlbext oracle constants, decoder controls, and kernel pinning."""
import struct
import unittest
import zlib

import check_tlbext
import run
import tlbext


def make_block(corrupt_seq=None, fail_fast=False, nonce=42):
    control, first, counts = tlbext.GROUP
    ids = [control, *range(first, first + len(counts) - 1)]
    keys = [(cid, i) for cid, n in zip(ids, counts, strict=True) for i in range(n)]
    n = len(keys)
    rows = []
    for seq, key in enumerate(keys, 1):
        word = tlbext.EXPECTED[key]
        obs = word ^ 1 if seq == corrupt_seq else word
        flag = 1 if (fail_fast and seq == corrupt_seq) else 0
        rows.append((seq, *key, flag, word, obs, 0, 0, nonce))
    if fail_fast and corrupt_seq is not None:
        rows = rows[:corrupt_seq]
        n = len(rows)
    payload = struct.pack(">3IQ7I", 0x4E363450, 1, 56 + 40 * n, nonce, 0, 8 << 20, n, 0, n + 1, 0, 0)
    payload += b"".join(struct.pack(">8IQ", *r) for r in rows) + b"END!"
    return payload + struct.pack(">I", zlib.crc32(payload))


class TlbextTests(unittest.TestCase):
    def test_inventory_and_constants(self):
        control, first, counts = tlbext.GROUP
        self.assertEqual((control, first, sum(counts)), (4299, 4200, 111))
        self.assertEqual(tlbext.WORDS[4299], [0x544C4232])
        self.assertEqual(tlbext.CHECKPOINTS, (59,))
        keys = [(cid, i) for cid, n in zip([control, *range(first, first + len(counts) - 1)], counts) for i in range(n)]
        self.assertEqual(list(tlbext.EXPECTED), keys)
        # TLB Modified (4202): ExcCode=1 -> Cause & 0x7C == 0x04, BD sets bit 31.
        self.assertEqual(tlbext.WORDS[4202][2], 0x00000004)
        self.assertEqual(tlbext.WORDS[4202][10], 0x80000004)
        # Register and immediate traps (4205, 4207): ExcCode=13 -> 0x34 (ordinary) and 0x80000034 (BD).
        for cid in (4205, 4207):
            self.assertEqual(tlbext.WORDS[cid][1::2], [0x34, 0x34, 0x34, 0x80000034, 0x34, 0x80000034])

    def test_negative_controls(self):
        rows = run.decode_block("next_tlbext", 42, make_block(), 0)
        self.assertEqual(len(rows), 111)
        with self.assertRaises(ValueError):
            run.decode_block("next_tlbext", 42, make_block(corrupt_seq=111), 0)
        with self.assertRaises(run.FailedObservation):
            run.decode_block("next_tlbext", 42, make_block(corrupt_seq=20, fail_fast=True), 0)

    def test_kernel_checker_rejects_mutations(self):
        base = check_tlbext.BASE
        end = base + len(check_tlbext.KERNEL)
        symbols = f"{base:08x} <probe_tlbext>:\n{end:08x} <probe_tlbext_end>:\n"
        offset = 0x1000 + base - 0x80000400
        image = bytearray(offset) + bytearray(check_tlbext.KERNEL)
        self.assertEqual(check_tlbext.check_image(symbols, bytes(image)), base)
        for pos in (0, 4, len(check_tlbext.KERNEL) // 2 & ~3, len(check_tlbext.KERNEL) - 4):
            image[offset + pos + 3] ^= 1
            with self.assertRaises(ValueError):
                check_tlbext.check_image(symbols, bytes(image))
            image[offset + pos + 3] ^= 1
        with self.assertRaises(ValueError):
            check_tlbext.check_image(f"{base + 16:08x} <probe_tlbext>:\n{end + 16:08x} <probe_tlbext_end>:\n", bytes(image))
