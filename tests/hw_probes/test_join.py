"""Host controls for the paired cache and SP DMA fixture."""
import struct
import unittest

from check_join import IDLE, KERNEL, check_image
from join import BASE, GROUP, EXPECTED
from run import decode
from test_run import session


def fixture(change=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if change:
            change(rows)
    return session(replace)


class JoinTests(unittest.TestCase):
    def test_distinct_banks_and_writeback(self):
        self.assertEqual(GROUP, (1088, 1060, [1] + [6]*20))
        steps, rows = decode('next_join', 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 121))
        for base, old in [(1060, 0x13579BDF), (1070, 0x2468ACE0)]:
            def data(n):
                return [r[5] for r in rows if r[1] == base+n and r[2] < 5]
            dirty, transferred, second = 0x89ABCDEF, 0x55667788, 0x99AABBCC
            self.assertEqual(data(0), [dirty, old, old, dirty, dirty])
            self.assertEqual(data(1)[:4], [old, old, transferred, transferred])
            self.assertEqual(data(2)[1:4], [transferred, 0x7777, dirty])
            self.assertEqual(data(3), [old, transferred, second, old, dirty])
            self.assertEqual(data(8)[1:], [transferred, dirty, transferred, second])
            self.assertEqual(data(9)[3:], [transferred, second])

    def test_every_field_pinned_even_when_guest_agrees(self):
        for n in range(121):
            def corrupt(rows):
                rows[n][4] ^= 1
                rows[n][5] ^= 1
            with self.subTest(record=n), self.assertRaises(ValueError):
                decode('next_join', 42, fixture(corrupt))
        for field in (6, 7):
            with self.assertRaises(ValueError):
                decode('next_join', 42, fixture(lambda rows: rows[-1].__setitem__(field, 1)))

    def test_trigger_pcs_and_timeouts(self):
        words = struct.unpack('>794I', KERNEL)
        # Each address follows the SW of a trigger PC into result slot 5.
        pcs = [BASE+4*(i+1) for i, w in enumerate(words) if w == 0xAC820014]
        self.assertEqual(pcs, [EXPECTED[cid, 5] for cid in range(1060, 1080)])
        for i, pc in enumerate(pcs):
            trigger = {0: 0xBD190000, 5: 0xBD012000, 6: 0xBD150000}.get(i % 10, 0xAD63000C)
            self.assertEqual(words[(pc-BASE)//4], trigger)
        self.assertEqual(KERNEL.count(struct.pack('>8I', *IDLE)), 19)
        with self.assertRaises(ValueError):
            decode('next_join', 42, fixture(lambda rows: rows[0].__setitem__(5, 0)))

    def test_bounds_and_all_instructions(self):
        symbols = '80000690 <probe_join>:\n800012f8 <probe_join_end>:\n'
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), 0x80000690)
        for offset in range(0x1290, len(rom), 4):
            rom[offset+3] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[offset+3] ^= 1
        for bad in ('', symbols*2, symbols.replace('690', '694'), symbols.replace('2f8', '2f4')):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
        with self.assertRaises(ValueError):
            check_image(symbols, rom[:-1])
