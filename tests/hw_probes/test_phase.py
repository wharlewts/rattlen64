"""Cross-check the entire IP2 instruction and result matrix."""
import struct
import unittest

from check_phase import BASE, KERNEL, check_image, dispatch
import check_gap
import check_fine
import gap
import fine
from phase import TRIALS, EXPECTED, pcs
from run import decode
from test_run import session


def fixture(changed=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if changed is not None:
            rows[changed][4] ^= 0x400
            rows[changed][5] ^= 0x400
    return session(replace)


class PhaseTests(unittest.TestCase):
    def test_telemetry(self):
        steps, rows = decode("next_phase", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 61))
        self.assertEqual([row[5] for row in rows], [0x50485331] + [0x201]*60)
        for i in range(61):
            with self.subTest(row=i), self.assertRaises(ValueError):
                decode("next_phase", 42, fixture(i))

    def test_match_prior_trials(self):
        pairs = ((1183, 0), (1184, 0), (1301, 3), (1302, 3), (1305, 0), (1305, 3))
        for cid, (old, index) in enumerate(pairs, 1340):
            module, checker = (gap, check_gap) if old < 1300 else (fine, check_fine)
            store, sample = module.pcs(old, index)
            for row in range(10):
                self.assertEqual(pcs(cid, row), (store, sample))
            start = TRIALS[cid-1340][0] - BASE
            end = sample - BASE + 23*4
            # Only word 8 changes to JR t6. The delay slot and all subsequent
            # instructions remain the same at their original linked addresses.
            original = bytearray(checker.KERNEL[start:end])
            self.assertEqual(original[32:36], bytes(4))
            original[32:36] = struct.pack(">I", 0x01C00008)
            self.assertEqual(KERNEL[start:end], original)
            for offset in (40, 44, 48):
                self.assertEqual(original[offset:offset+4], bytes(4))

    def test_dispatch(self):
        words = dispatch()
        self.assertEqual(words.count(0x00A0F809), 10)
        self.assertEqual(words.count(0xF), 10)
        targets = [word & 0xFFFF for word in words if word >> 16 == 0x24AE]
        self.assertEqual(targets, [40, 48, 44, 40, 48])
        pending = []
        rows = []
        for word in words:
            if word >> 16 == 0xBCB0:
                pending.append(word & 0xFFFF)
            if word == 0x00A0F809:
                rows.append(pending)
                pending = []
        self.assertEqual(rows, [list(range(0, 320, 32)), [], [64], [96], [128],
                                [64, 96, 128], [], [], [], []])

    def test_all_words(self):
        symbols = "80000690 <probe_phase>:\n800025b8 <probe_phase_end>:\n"
        image = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, image), BASE)
        for i in range(0x1290, len(image), 4):
            image[i+3] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, image)
            image[i+3] ^= 1
        for bad in ("", symbols * 2, symbols.replace("25b8", "3900")):
            with self.assertRaises(ValueError):
                check_image(bad, image)
