"""Offline checks for next_rspvu oracle constants, microcode pinning, and decoder controls."""
import struct
import unittest
import zlib

import check_rspvu
import rspvu
import run


def make_block(corrupt_seq=None, fail_fast=False, nonce=42):
    control, first, counts = rspvu.GROUP
    ids = [control, *range(first, first + len(counts) - 1)]
    keys = [(cid, i) for cid, n in zip(ids, counts, strict=True) for i in range(n)]
    n = len(keys)
    rows = []
    for seq, key in enumerate(keys, 1):
        word = rspvu.EXPECTED[key]
        obs = word ^ 1 if seq == corrupt_seq else word
        flag = 1 if (fail_fast and seq == corrupt_seq) else 0
        rows.append((seq, *key, flag, word, obs, 0, 0, nonce))
    if fail_fast and corrupt_seq is not None:
        rows = rows[:corrupt_seq]
        n = len(rows)
    payload = struct.pack(">3IQ7I", 0x4E363450, 1, 56 + 40 * n, nonce, 0, 8 << 20, n, 0, n + 1, 0, 0)
    payload += b"".join(struct.pack(">8IQ", *r) for r in rows) + b"END!"
    return payload + struct.pack(">I", zlib.crc32(payload))


class RspvuTests(unittest.TestCase):
    def test_inventory_and_constants(self):
        control, first, counts = rspvu.GROUP
        self.assertEqual((control, first, sum(counts)), (4399, 4300, 126))
        self.assertEqual(rspvu.WORDS[4399], [0x52535056, 3])
        self.assertEqual(rspvu.CHECKPOINTS, (62,))
        self.assertEqual(len(rspvu.UCODE_WORDS), 389)
        self.assertEqual(rspvu.UCODE_WORDS[-2:], [13, 0])  # BREAK + delay NOP
        keys = [(cid, i) for cid, n in zip([control, *range(first, first + len(counts) - 1)], counts) for i in range(n)]
        self.assertEqual(list(rspvu.EXPECTED), keys)

    def test_negative_controls(self):
        rows = run.decode_block("next_rspvu", 42, make_block(), 0)
        self.assertEqual(len(rows), 126)
        with self.assertRaises(ValueError):
            run.decode_block("next_rspvu", 42, make_block(corrupt_seq=126), 0)
        with self.assertRaises(run.FailedObservation):
            run.decode_block("next_rspvu", 42, make_block(corrupt_seq=1, fail_fast=True), 0)

    def test_kernel_and_microcode_checker_rejects_mutations(self):
        base = check_rspvu.BASE
        end = base + len(check_rspvu.KERNEL)
        cnt_addr = check_rspvu.IMEM_COUNT_ADDR
        imem_addr = check_rspvu.IMEM_WORDS_ADDR
        seed_addr = check_rspvu.DMEM_SEED_ADDR
        symbols = (
            f"{base:08x} <probe_rspvu>:\n"
            f"{end:08x} <probe_rspvu_end>:\n"
            f"{cnt_addr:08x} <rspvu_imem_count>:\n"
            f"{imem_addr:08x} <rspvu_imem_words>:\n"
            f"{seed_addr:08x} <rspvu_dmem_seed>:\n"
        )
        size = 0x1000 + (seed_addr - 0x80000400) + len(check_rspvu.DMEM_SEED)
        image = bytearray(size)
        k_off = 0x1000 + base - 0x80000400
        c_off = 0x1000 + cnt_addr - 0x80000400
        i_off = 0x1000 + imem_addr - 0x80000400
        s_off = 0x1000 + seed_addr - 0x80000400
        image[k_off:k_off + len(check_rspvu.KERNEL)] = check_rspvu.KERNEL
        struct.pack_into(">I", image, c_off, len(rspvu.UCODE_WORDS))
        image[i_off:i_off + len(check_rspvu.IMEM_BYTES)] = check_rspvu.IMEM_BYTES
        image[s_off:s_off + len(check_rspvu.DMEM_SEED)] = check_rspvu.DMEM_SEED
        self.assertEqual(check_rspvu.check_image(symbols, bytes(image)), base)
        # Flip MIPS driver, IMEM count, RSP microcode, and DMEM seed bytes.
        for bad_off in (k_off + 3, c_off + 3, i_off + 3, i_off + len(check_rspvu.IMEM_BYTES) - 1, s_off + 11):
            image[bad_off] ^= 1
            with self.assertRaises(ValueError):
                check_rspvu.check_image(symbols, bytes(image))
            image[bad_off] ^= 1
