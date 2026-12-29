"""Controls for each MI source, acknowledgement and handler instruction."""
import struct
import unittest

from check_irq import BASE, KERNEL, check_image
from irq import EXPECTED, GROUP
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


class IRQTests(unittest.TestCase):
    def test_controls(self):
        self.assertEqual(GROUP, (1280, 1281, [3] + [24]*5))
        steps, rows = decode("next_irq", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 123))
        samples = [0xcafebabe, 0x250008, 0, 64, 320]
        for n, src in enumerate((16, 32, 4, 8, 8)):
            words = [r[5] for r in rows if r[1] == 1281 + n]
            self.assertEqual(words[:4], [0, src, samples[n], 0])
            self.assertEqual(words[4:12], [0x401, 0, 1, 0x400, 0x400, 0x400, src, src])
            self.assertEqual(words[12:18], [1, 0x400, 0x403, 1, src, src])
            self.assertEqual(words[18:], [0x401, 0, 0, src, 0, 0x34000000])

    def test_reject_corrupt_predictions(self):
        for index in range(123):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_irq", 42, fixture(index))

    def test_status_windows(self):
        for start, size in ((0xAEC, 64), (0xC3C, 64), (0xD88, 64), (0xEF8, 129)):
            pos = start - 0x690
            self.assertEqual(struct.unpack_from(">I", KERNEL, pos-4)[0], 0x40896000)
            self.assertEqual(KERNEL[pos:pos+4*size], bytes(4*size))
            self.assertEqual(struct.unpack_from(">I", KERNEL, pos+4*size)[0], 0x40096000)

    def test_link_bounds_every_word_and_sentinel(self):
        symbols = "80000690 <probe_irq>:\n80001278 <probe_irq_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        rom.extend(bytes(0x10000 - len(rom)))
        rom.extend(bytes.fromhex("cafebabe 1337c0de 0badf00d faceb00c"))
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in [*range(0x1290, 0x1290+len(KERNEL), 4), *range(0x10000, len(rom))]:
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("278", "274")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
