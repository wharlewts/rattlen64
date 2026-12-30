"""Offline checks for next_fpext oracle constants, decoder controls, and kernel pinning."""
import struct
import unittest
import zlib

import check_fpext
import fpext
import run


def make_block(corrupt_seq=None, fail_fast=False, nonce=42):
    control, first, counts = fpext.GROUP
    ids = [control, *range(first, first + len(counts) - 1)]
    keys = [(cid, i) for cid, n in zip(ids, counts, strict=True) for i in range(n)]
    n = len(keys)
    rows = []
    for seq, key in enumerate(keys, 1):
        word = fpext.EXPECTED[key]
        obs = word ^ 1 if seq == corrupt_seq else word
        flag = 1 if (fail_fast and seq == corrupt_seq) else 0
        rows.append((seq, *key, flag, word, obs, 0, 0, nonce))
    if fail_fast and corrupt_seq is not None:
        rows = rows[:corrupt_seq]
        n = len(rows)
    payload = struct.pack(">3IQ7I", 0x4E363450, 1, 56 + 40 * n, nonce, 0, 8 << 20, n, 0, n + 1, 0, 0)
    payload += b"".join(struct.pack(">8IQ", *r) for r in rows) + b"END!"
    return payload + struct.pack(">I", zlib.crc32(payload))


class FpextTests(unittest.TestCase):
    def test_inventory_and_constants(self):
        control, first, counts = fpext.GROUP
        self.assertEqual((control, first, sum(counts)), (4199, 4100, 119))
        self.assertEqual(fpext.WORDS[4199], [0x46504558])
        self.assertEqual(fpext.CHECKPOINTS, (61,))
        keys = [(cid, i) for cid, n in zip([control, *range(first, first + len(counts) - 1)], counts) for i in range(n)]
        self.assertEqual(list(fpext.EXPECTED), keys)
        # FS=1 RM=RN flushes to +0.0; FS=1 RM=RP flushes to +min_normal (0x00800000).
        self.assertEqual(fpext.WORDS[4100][:4], [0x00000000, 0x0100300C, 0x00800000, 0x0100300E])
        # VR4300i QNaN patterns for SQRT(-1.0): 0x7FBFFFFF (S), 0x7FF7FFFF (D hi).
        self.assertEqual(fpext.WORDS[4107][2], 0x7FBFFFFF)
        self.assertEqual(fpext.WORDS[4107][8], 0x7FF7FFFF)
        # All 16 C.cond masks for (-0,+0), (1,2), (QNaN,1).
        self.assertEqual(fpext.WORDS[4106][:6], [0xCCCC, 0, 0xF0F0, 0, 0xAAAA, 0xFF00])
        self.assertEqual(fpext.WORDS[4106][:6], fpext.WORDS[4106][6:])

    def test_negative_controls(self):
        rows = run.decode_block("next_fpext", 42, make_block(), 0)
        self.assertEqual(len(rows), 119)
        with self.assertRaises(ValueError):
            run.decode_block("next_fpext", 42, make_block(corrupt_seq=119), 0)
        with self.assertRaises(run.FailedObservation):
            run.decode_block("next_fpext", 42, make_block(corrupt_seq=5, fail_fast=True), 0)

    def test_kernel_checker_rejects_mutations(self):
        base = check_fpext.BASE
        end = base + len(check_fpext.KERNEL)
        symbols = f"{base:08x} <probe_fpext>:\n{end:08x} <probe_fpext_end>:\n"
        offset = 0x1000 + base - 0x80000400
        image = bytearray(offset) + bytearray(check_fpext.KERNEL)
        self.assertEqual(check_fpext.check_image(symbols, bytes(image)), base)
        for pos in (0, 4, len(check_fpext.KERNEL) // 2 & ~3, len(check_fpext.KERNEL) - 4):
            image[offset + pos + 3] ^= 1
            with self.assertRaises(ValueError):
                check_fpext.check_image(symbols, bytes(image))
            image[offset + pos + 3] ^= 1
        # Full disassembly path must reject missing C.cond encoding.
        fake_dis = f"{base:08x} <probe_fpext>:\n{base:08x}:\t00000000 \tnop\n{end:08x} <probe_fpext_end>:\n"
        with self.assertRaises(ValueError):
            check_fpext.check_image(fake_dis, bytes(image))
