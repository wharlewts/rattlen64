"""SP_STATUS controls and paired-record corruption tests."""
import unittest

from check_regs import BASE, KERNEL, check_image, command
from regs import EXPECTED, GROUP, WORDS
from run import decode
from test_run import session


def fixture(change=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if change:
            change(rows)
    return session(replace)


class RegisterTests(unittest.TestCase):
    def test_sdk_command_and_read_fields(self):
        # SDK 5.2 header/rcp.htm lines 230–245 and 257–264.
        for i in range(8):
            bit = 1 << i
            self.assertEqual(command(bit, 0), 0x200 << (2*i))
            self.assertEqual(command(0, bit), 0x400 << (2*i))
            with self.assertRaises(ValueError):
                command(bit, bit)
            on, again, off, off_again, full, missing, repeat, reset = WORDS[1130+i]
            self.assertEqual((on, off, missing), (1 | (128 << i), 1, 0x7f81 ^ (128 << i)))
            self.assertEqual((again, off_again, repeat, reset), (on, off, missing, 1))
            self.assertEqual(on ^ off, full ^ missing)
        self.assertEqual(command(0x55, 0xaa), 0x01333200)
        self.assertEqual(command(0xaa, 0x55), 0x00cccc00)

    def test_control_fields(self):
        self.assertEqual(GROUP, (1121, 1130, [3]+[8]*8+[4, 4]))
        steps, rows = decode('next_regs', 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 75))
        self.assertEqual([r[5] for r in rows[-8:]],
                         [0x61, 0x7fe1, 0x5561, 0x2ae1, 0x2ae1, 0x61, 1, 0])

    def test_reject_corruption(self):
        for index in range(75):
            def corrupt(rows):
                rows[index][4] ^= 0x80
                rows[index][5] ^= 0x80
            with self.subTest(index=index), self.assertRaises(ValueError):
                decode('next_regs', 42, fixture(corrupt))
        for field in (6, 7):
            with self.assertRaises(ValueError):
                decode('next_regs', 42, fixture(lambda rows: rows[-1].__setitem__(field, 1)))

    def test_linked_words(self):
        symbols = '80000690 <probe_regs>:\n800008e4 <probe_regs_end>:\n'
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i+3] ^= 1
            with self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i+3] ^= 1
        for bad in (symbols*2, symbols.replace('8e4', '8e0'), symbols.replace('690', '694')):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
