"""Mutate AI queue records and linked transfer instructions."""
import struct
import unittest

from ai_queue import EXPECTED, TRIALS
from check_queue import BASE, KERNEL, check_image
from run import decode
from test_run import session


def fixture(corrupt=None, timeout=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if corrupt is not None:
            rows[corrupt][4] ^= 1
            rows[corrupt][5] ^= 1
        if timeout is not None:
            del rows[1:]
            rows[0][4:8] = [0, 0, timeout, EXPECTED[1320, 0]]
    return session(replace)


class QueueTests(unittest.TestCase):
    def test_control_matrix(self):
        steps, rows = decode("next_queue", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 115))
        self.assertEqual(TRIALS[0], (0, 0))
        self.assertEqual(set(TRIALS[1:]), {(64, 0), (64, 64), (64, 1024),
                                          (1024, 0), (1024, 64), (1024, 1024)})
        for cid, (second, third) in enumerate(TRIALS, 1321):
            status = 0xc0000001 if second else 0x40000000
            words = [r[5] for r in rows if r[1] == cid]
            self.assertEqual(words[:6], [0x40000000, 4, status, status, 0, 0x40000000])
            self.assertEqual(words[6:10], [int((third or second) != 64), 1, 4 if second else 0, 0])
            self.assertEqual(words[10:], [0]*6)

    def test_failed_stages_and_bad_data(self):
        for stage in range(1, 16):
            with self.subTest(timeout=stage), self.assertRaises(ValueError):
                decode("next_queue", 42, fixture(timeout=stage), discovery=True)
        for n in range(115):
            with self.subTest(row=n), self.assertRaises(ValueError):
                decode("next_queue", 42, fixture(corrupt=n))

    def test_poll_bounds_and_buffer_extents(self):
        words = struct.unpack(">693I", KERNEL)
        self.assertEqual(words.count(0x3c0d0004), 15)
        self.assertEqual(words.count(0x15a0fffb), 15)
        self.assertEqual(words.count(0x340d1000), 7)
        self.assertEqual(words.count(0x340d0300), 1)
        requests = [(words[i-3] & 0xffff, words[i-1] & 0xffff)
                    for i, w in enumerate(words) if w == 0xad0b0004]
        self.assertEqual(requests, [(1024*slot, size) for trial in TRIALS
                                    for slot, size in enumerate((256, *trial)) if size])
        for address, length in requests:
            self.assertEqual((address | length) & 7, 0)
            self.assertLessEqual(address+length, 768*4)

    def test_link_bounds_and_every_word(self):
        symbols = "80000690 <probe_queue>:\n80001164 <probe_queue_end>:\n"
        image = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, image), BASE)
        for i in range(0x1290, len(image), 4):
            image[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("1164", "1160")):
            with self.assertRaises(ValueError):
                check_image(bad, image)
