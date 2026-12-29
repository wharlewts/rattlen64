"""Host checks for the preregistered offset sweep."""
import struct
import unittest

import check_offsets
import offsets
from run import decode
from test_ip2_predictions import fixture


class OffsetChecks(unittest.TestCase):
    def test_emitted_words(self):
        symbols = "80000690 <probe_offsets>:\n80002fd8 <probe_offsets_end>:\n"
        image = bytearray(0x1290) + check_offsets.KERNEL
        self.assertEqual(check_offsets.check_image(symbols, image), 0x80000690)
        for bad in ("", symbols * 2, symbols.replace("0690", "06a0")):
            with self.assertRaises(ValueError):
                check_offsets.check_image(bad, image)
        for offset in range(0x1290, len(image), 4):
            image[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                check_offsets.check_image(symbols, image)
            image[offset] ^= 1

    def test_measurements(self):
        _, rows = decode("next_offsets", 42, fixture(offsets))
        self.assertEqual([r[5] for r in rows], [0x4F465331] + [0x201] * 100)
        for seq in range(len(rows)):
            with self.subTest(seq=seq), self.assertRaises(ValueError):
                decode("next_offsets", 42, fixture(offsets, seq))

    def test_equal_prestore_work(self):
        kernel = check_offsets.KERNEL
        words = struct.unpack(f">{len(kernel)//4}I", kernel)
        # Follow all 25 dispatch delay slots and the computed jump.
        targets = [w & 0xffff for w in words if w >> 16 == 0x24ae]
        self.assertEqual(targets, [40] * 5 + [44] * 5 + [52] * 5 + [60] * 5 + [64] * 5)
        for n, displacement in enumerate(targets):
            base = 0x80001100 + n * 320
            start = (base - 0x80000690) // 4
            self.assertEqual(words[start+7:start+10], (0x8D980008, 0x01C00008, 0))
            target = start + displacement // 4
            self.assertEqual(words[target:target+7], (0, 0, 0, 0x40096800, 0, 0x340F0001, 0xAD8F000C))
            for index in range(4):
                store, sample = offsets.pcs(1430+n, index)
                self.assertEqual(store, base + displacement + 24)
                early = (sample - 0x80000690) // 4
                self.assertEqual(words[target+7:early], (0,) * (early-target-7))
                self.assertEqual(words[early], 0x40186800)
        self.assertEqual([w & 0xffff for w in words if w >> 16 == 0xbcb4], list(range(0, 320, 32)))
        calls = [words[i-3:i-1] for i, w in enumerate(words) if w == 0x00A0F809]
        self.assertEqual(calls, [(0, 0), (0xBCB00060, 0), (0, 0xBCB00080),
                                 (0xBCB00060, 0xBCB00080)])

    def test_frozen_predictions(self):
        h1 = (["1111", "1010", "1010", "1010", "0000"] * 2
              + ["1111", "1010", "1010", "1010", "1000"]
              + ["1111", "1111", "1111", "1111", "1100"] * 2)
        l3 = h1.copy()
        l3[16:20] = ["1010", "1010", "1010", "1000"]
        l2 = l3.copy()
        l2[20:] = ["1010", "1010", "1010", "1010", "1000"]
        for cutoff, strings in ((4, h1), (3, l3), (2, l2)):
            for cid, bits in enumerate(strings, 1430):
                actual = [offsets.predict_word(cid, i, cutoff) for i in range(4)]
                self.assertEqual(actual, [0x201 | (int(bit) << 10) for bit in bits])
        with self.assertRaises(ValueError):
            offsets.predict_word(1430, 0, 6)

    def test_scores_preserve_first_errors(self):
        words = offsets.EXPECTED.copy()
        self.assertEqual(offsets.score(words), dict(trials=100, h0_errors=0, h1_errors=67,
                                                    l3_errors=60, l2_errors=51, context_errors=0))
        words[1430, 0] ^= 1
        self.assertEqual(offsets.score(words)["context_errors"], 1)
        words[1455, 0] ^= 1
        with self.assertRaises(ValueError):
            offsets.score(words)
        del words[1430, 0]
        with self.assertRaises(ValueError):
            offsets.score(words)
