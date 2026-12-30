"""Offline checks for next_silicon2 oracle constants, decoder controls, and kernel pinning."""
import struct
import unittest
import zlib

import check_silicon2
import run
import silicon2


def make_block(corrupt_seq=None, fail_fast=False, nonce=42):
    control, first, counts = silicon2.GROUP
    ids = [control, *range(first, first + len(counts) - 1)]
    keys = [(cid, i) for cid, n in zip(ids, counts, strict=True) for i in range(n)]
    n = len(keys)
    rows = []
    for seq, key in enumerate(keys, 1):
        word = silicon2.EXPECTED[key]
        obs = word ^ 1 if seq == corrupt_seq else word
        flag = 1 if (fail_fast and seq == corrupt_seq) else 0
        rows.append((seq, *key, flag, word, obs, 0, 0, nonce))
    if fail_fast and corrupt_seq is not None:
        rows = rows[:corrupt_seq]
        n = len(rows)
    payload = struct.pack(">3IQ7I", 0x4E363450, 1, 56 + 40 * n, nonce, 0, 8 << 20, n, 0, n + 1, 0, 0)
    payload += b"".join(struct.pack(">8IQ", *r) for r in rows) + b"END!"
    return payload + struct.pack(">I", zlib.crc32(payload))


class Silicon2Tests(unittest.TestCase):
    def test_inventory_and_constants(self):
        control, first, counts = silicon2.GROUP
        self.assertEqual((control, first, sum(counts)), (4599, 4500, 72))
        self.assertEqual(silicon2.WORDS[4599], [0x53493032])
        self.assertEqual(silicon2.CHECKPOINTS, (38,))
        keys = [(cid, i) for cid, n in zip([control, *range(first, first + len(counts) - 1)], counts) for i in range(n)]
        self.assertEqual(list(silicon2.EXPECTED), keys)
        # RSP BREAK with BROKE=1 (4500), RSP SINGLE_STEP delay slots (4501).
        self.assertEqual(silicon2.WORDS[4500], [0x43, 1, 0x43, 1])
        self.assertEqual(silicon2.WORDS[4501], [0x4, 0x40, 0x1111, 0x600D, 0x40, 0x000C0044])
        # TLB large PageMask unaligned PFN reads (4502) & OOB Index/Wired TLBWI/TLBWR (4503).
        self.assertEqual(silicon2.WORDS[4502], [0xAA000000, 0xAA001111, 0xBB005555, 0xBB001111])
        self.assertEqual(silicon2.WORDS[4503], [0x25, 0x10500055, 0x00010021, 1, 1])
        # SP DMEM SWL/SWR/SDL/SDR (4505) & Cart ROM LL/SC/SCD rt updates (4506).
        self.assertEqual(silicon2.WORDS[4505][0], 0x44556677)
        self.assertEqual(silicon2.WORDS[4506], [1, 0, 1, 0])
        # DPC_STATUS conflicts masked & 0x07 (4507), AI_STATUS/VI_CTRL (4509), MI_MODE NO-OPs (4510).
        self.assertEqual(silicon2.WORDS[4507], [0, 0, 0, 1, 2, 4])
        self.assertEqual(silicon2.WORDS[4509], [0x01100000, 0x03100000, 0x00010000, 0x0001FFFC])
        self.assertEqual(silicon2.WORDS[4510], [0xAA, 0, 0xAA, 0, 0x100, 0x200])
        # User 32-bit DMFC0 raises RI=10 (4511.9).
        self.assertEqual(silicon2.WORDS[4511][-2:], [0x0001010B, 0x0001010A])

    def test_negative_controls(self):
        rows = run.decode_block("next_silicon2", 42, make_block(), 0)
        self.assertEqual(len(rows), 72)
        with self.assertRaises(ValueError):
            run.decode_block("next_silicon2", 42, make_block(corrupt_seq=72), 0)
        with self.assertRaises(run.FailedObservation):
            run.decode_block("next_silicon2", 42, make_block(corrupt_seq=20, fail_fast=True), 0)
        with self.assertRaises(ValueError):
            run.decode_block("next_silicon2", 43, make_block(nonce=42), 0)

    def test_kernel_checker_rejects_mutations(self):
        base = check_silicon2.BASE
        end = base + len(check_silicon2.KERNEL)
        symbols = f"{base:08x} <probe_silicon2>:\n{end:08x} <probe_silicon2_end>:\n"
        offset = 0x1000 + base - 0x80000400
        image = bytearray(offset) + bytearray(check_silicon2.KERNEL)
        self.assertEqual(check_silicon2.check_image(symbols, bytes(image)), base)
        for pos in (0, 4, len(check_silicon2.KERNEL) // 2 & ~3, len(check_silicon2.KERNEL) - 4):
            image[offset + pos + 3] ^= 1
            with self.assertRaises(ValueError):
                check_silicon2.check_image(symbols, bytes(image))
            image[offset + pos + 3] ^= 1
        with self.assertRaises(ValueError):
            check_silicon2.check_image(f"{base:08x} <probe_silicon2>:\n{end - 4:08x} <probe_silicon2_end>:\n", bytes(image))
