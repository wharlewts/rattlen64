"""Independent checks for FIFO transition records and linked code."""
import unittest

from check_fifo import KERNEL, check_image
from fifo import EXPECTED
from run import decode
from test_run import session


class FifoTests(unittest.TestCase):
    def test_every_instruction(self):
        symbols = f"80000400 <probe_fifo>:\n{0x80000400+len(KERNEL):08x} <probe_fifo_end>:"
        image = bytearray(4096) + KERNEL
        self.assertEqual(check_image(symbols, image), 0x80000400)
        for i in range(4096, len(image), 4):
            image[i] ^= 1
            with self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i] ^= 1

    def test_every_output(self):
        def fixture(change):
            def replace(rows):
                rows[:] = [[n, cid, i, 0, w, w, 0, 0, 42]
                           for n, ((cid, i), w) in enumerate(EXPECTED.items(), 1)]
                if change is not None:
                    rows[change][4] ^= 1
                    rows[change][5] ^= 1
            return session(replace)
        self.assertEqual(len(decode("next_fifo", 42, fixture(None))[1]), 16)
        for i in range(16):
            with self.assertRaises(ValueError):
                decode("next_fifo", 42, fixture(i))
