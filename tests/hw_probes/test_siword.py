"""Distinguish four-byte register semantics from high-byte readback."""
from collections import Counter
import struct
import unittest

from check_siword import BASE, KERNEL, RAW_PAIR, check_image
from physical import build_pair
from run import decode
from siword import EXPECTED, GROUP, RAW, STATUS, WRITES, diagnose, predicted
from test_run import session


def stream(words, discovery):
    def replace(rows):
        rows[:] = [[seq, *k, 0, 0, 0, words[k], w, 42] if discovery else
                   [seq, *k, 0, words[k], words[k], 0, 0, 42]
                   for seq, (k, w) in enumerate(EXPECTED.items(), 1)]
    return session(replace)


class SIWordTests(unittest.TestCase):
    def test_raw_and_low_bits(self):
        self.assertEqual(GROUP, (2050, 2051, [5, 22, 22, 22, 22, 22, 4]))
        self.assertEqual(len(EXPECTED), 119)
        self.assertEqual((len(RAW), WRITES[2056]), (102, (0x00275480,)))
        for key, address in RAW.items():
            self.assertLess(address & 0xffffff, 8 << 20)
            self.assertGreaterEqual(address & 0xffffff, 0x00270000)
            self.assertEqual(EXPECTED[key], (address % (1 << 24)) // 4 * 4)
        for cid in (2051, 2052):
            offsets = [v & 7 for v in WRITES[cid][1:9]]
            self.assertEqual(set(offsets), set(range(8)))
            self.assertTrue(all((a ^ b).bit_count() == 1 for a, b in zip(offsets, offsets[1:])))
        self.assertEqual({v >> 24 for v in WRITES[2054]}, {0, 255, *(1 << i for i in range(8))})
        self.assertEqual({v >> 24 for v in WRITES[2055]}, {0, 255, *(255 ^ (1 << i) for i in range(8))})
        report = diagnose(EXPECTED)
        self.assertEqual(report["low24_differences"], {1: 36, 4: 0, 8: 44})
        self.assertEqual((report["zero_differences"], report["echo_differences"]), (0, 36))
        self.assertEqual(report["nonzero_high"], {})
        self.assertTrue(report["repeat"] and report["controls"])

    def test_high_echo_and_drift(self):
        echoed = {**EXPECTED, **{key: value & ~3 for key, value in RAW.items()}}
        report = diagnose(echoed)
        self.assertEqual(report["low24_differences"][4], 0)
        self.assertEqual((report["zero_differences"], report["echo_differences"]), (36, 0))
        self.assertEqual(report["full_word_differences"], 36)
        high = diagnose({**EXPECTED, (2051, 2): 0x802b32c0})
        self.assertEqual(high["nonzero_high"], {"2051.2": 128})
        self.assertEqual(high["full_word_differences"], 1)
        self.assertFalse(high["repeat"])
        self.assertFalse(diagnose({**EXPECTED, (2056, 0): 0})["controls"])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            diagnose({(2050, 0): 0xdeadbeef})

    def test_fixture_and_output_mutations(self):
        with self.assertRaisesRegex(ValueError, "controller state"):
            build_pair("next_siword", None, None, None)
        for fixture in (None, "pak", "sticky", "both"):
            words = {k: predicted(*k, w, fixture) for k, w in EXPECTED.items()}
            changed = {k for k in EXPECTED if EXPECTED[k] != words[k]}
            self.assertEqual(changed, STATUS if fixture in ("sticky", "both") else set())
            self.assertTrue(diagnose(words)["controls"])
            self.assertEqual(decode("next_siword", 42, stream(words, True),
                                    discovery=True, fixture=fixture)[0], 100)
        self.assertEqual(decode("next_siword", 42, stream(EXPECTED, False))[0], 100)
        for key in EXPECTED:
            words = {**EXPECTED, key: EXPECTED[key] ^ (1 << 31)}
            for discovery in (False, True):
                with self.subTest(key=key, discovery=discovery), self.assertRaises(ValueError):
                    decode("next_siword", 42, stream(words, discovery), discovery=discovery)

    def test_immediate_and_post_sync_reads(self):
        stores = Counter(w & 0xffff for (w,) in struct.iter_unpack(">I", KERNEL)
                         if w >> 26 == 43 and (w >> 21) & 31 == 5)
        self.assertEqual(stores, {0: 51, 24: 2})
        self.assertEqual(KERNEL.count(RAW_PAIR), 51)
        # Reconstruct the complete input from each LUI/ORI pair.
        inputs = [int.from_bytes(part[-6:-4], "big") << 16 | int.from_bytes(part[-2:], "big")
                  for part in KERNEL.split(RAW_PAIR)[:-1]]
        self.assertEqual(inputs, [v for seq in WRITES.values() for v in seq])
        labels = "80000690 <probe_siword>:\n80001038 <probe_siword_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(labels, rom), BASE)
        for pos in range(0x1290, len(rom), 4):
            rom[pos+3] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check_image(labels, rom)
            rom[pos+3] ^= 1
        for bad in (labels * 2, labels.replace("1038", "1034"), labels.replace("0690", "0694")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
