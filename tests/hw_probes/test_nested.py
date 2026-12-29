"""Nested exception expectations and fail-stop controls."""
import struct
import unittest

from check_nested import BASE, KERNEL, check_image
from nested import EXPECTED, GROUP
from nested_controls import MUTATIONS, check_stop
from run import decode
from test_run import session


def fixture(bad=None):
    def replace(rows):
        rows[:] = [[seq, cid, index, 0, word, word, 0, 0, 42]
                   for seq, ((cid, index), word) in enumerate(EXPECTED.items(), 1)]
        if bad is not None:
            rows[bad][4] ^= 1
            rows[bad][5] ^= 1
    return session(replace)


class NestedTests(unittest.TestCase):
    def test_nested_keeps_epc_and_bd(self):
        self.assertEqual(GROUP, (1700, 1701, [4] + [12]*10))
        steps, rows = decode("next_nested", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 124))
        for cid in range(1701, 1711):
            w = [r[5] for r in rows if r[1] == cid]
            if cid <= 1704:
                self.assertEqual(w[:4], [1, 0, 0, 0])
                self.assertEqual(w[4], 2 if cid in (1702, 1703) else 0x182)
                self.assertEqual(w[6], 0x80000AB4 if cid == 1702 else 0x80000AA4)
                self.assertEqual(w[5] >> 31, int(cid != 1702))
            else:
                self.assertEqual(w[:2], [2, 0x182])
                self.assertEqual(w[2], 0x20 if cid & 1 else 0x80000020)
                self.assertEqual(w[3], 0x80000A88 if cid & 1 else 0x80000A78)
                self.assertEqual(w[4], 0x182)
                self.assertEqual(w[2] >> 31, w[5] >> 31)
                self.assertEqual(w[3], w[6])
            self.assertEqual(w[5] & 0x7C, 16 if cid in (1701, 1705, 1706) else 8)
            self.assertEqual(w[8:], [0x34000000, 0x5ABE, cid, 0])

    def test_linked_branch_and_fault_locations(self):
        def read(pc):
            return struct.unpack_from(">I", KERNEL, pc-0x690)[0]

        for pc, op in ((0xA78, 12), (0xAA4, 0x8CE30000), (0xB60, 0x8CE30000)):
            self.assertEqual(read(pc) >> 16, 0x1000)
            self.assertEqual(read(pc+4), op)
        self.assertEqual(read(0xA88), 12)
        self.assertEqual(read(0xAB4), 0x8CE30000)
        self.assertEqual(read(0xB68), 0x8CE30000)
        self.assertEqual(read(0xC00), 0x42000018)
        self.assertEqual(read(0xC04), 0x34090001)
        for name, pc, mutation, _, _ in MUTATIONS:
            with self.subTest(name=name):
                self.assertNotEqual(read(pc), mutation)

    def test_abort_requires_cleanup_and_no_later_activity(self):
        rows = [[n, cid, i, 0, 0, 0, w if cid < 1705 else 0, w]
                for n, ((cid, i), w) in enumerate(EXPECTED.items(), 1)]
        rows[0][6] = 1705
        rows[52][6] = 2
        self.assertEqual(len(check_stop(rows, 1705, 2)), 64)
        for index in (0, 1, 2, 3, 4, 51, 52, 64, 123):
            rows[index][6] ^= 1
            with self.subTest(index=index), self.assertRaises(ValueError):
                check_stop(rows, 1705, 2)
            rows[index][6] ^= 1

    def test_reject_wrong_result_even_if_guest_agrees(self):
        for index in range(124):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_nested", 42, fixture(index))

    def test_reject_bad_symbols_and_every_changed_word(self):
        symbols = "80000690 <probe_nested>:\n80000c74 <probe_nested_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("c74", "c78")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
