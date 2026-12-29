"""Corruption checks for the paired synthetic controller exchanges."""
import unittest

from check_si import KERNEL, POLL, check_image
from physical import build_pair
from run import decode
from si import EXPECTED, GROUP, WORDS, predicted
from test_run import session


def fixture(change=None):
    def replace(rows):
        rows[:] = [[seq, cid, i, 0, word, word, 0, 0, 42]
                   for seq, ((cid, i), word) in enumerate(EXPECTED.items(), 1)]
        if change:
            change(rows)
    return session(replace)


class SIProbeTests(unittest.TestCase):
    def test_fixtures_change_only_selected_fields(self):
        status = {(1089, 1)} | {(cid, i) for cid in (1090, 1091, 1095, 1096) for i in (0, 2)}
        pak = {(1092, 1)}
        for mode, changes in [(None, set()), ("pak", pak), ("sticky", status), ("both", status | pak)]:
            result = {key: predicted(*key, w, mode) for key, w in EXPECTED.items()}
            self.assertEqual({k for k in result if result[k] != EXPECTED[k]}, changes)
            for key in changes:
                self.assertEqual(result[key], 0x050001fe if key in pak else EXPECTED[key] | 8)

    def test_discovery_only_controller(self):
        with self.assertRaisesRegex(ValueError, "controller state"):
            build_pair("next_si", None, None, None)

    def test_packets(self):
        self.assertEqual(GROUP, (1089, 1090, [3, 4, 4, 16, 2, 3, 4, 4, 16, 2, 3]))
        steps, rows = decode('next_si', 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 61))
        for cid, prefix in [(1092, 'ff010300050002fe'), (1097, 'ff01040100000000fe')]:
            packet = b''.join(r[5].to_bytes(4, 'big') for r in rows if r[1] == cid)
            self.assertEqual(len(packet), 64)
            self.assertTrue(packet.startswith(bytes.fromhex(prefix)))
            self.assertEqual(packet[-1], 0)
            self.assertEqual(WORDS[cid+1], (0x1122, 0x3344))
            self.assertEqual(WORDS[cid+2][-1] & 255, 1)
            for transfer in (cid-2, cid-1):
                self.assertEqual(WORDS[transfer], (0x1000, 2, 0, 0))

    def test_corrupt_guest_words(self):
        for index in range(61):
            def corrupt(rows):
                rows[index][4] ^= 1
                rows[index][5] ^= 1
            with self.subTest(index=index), self.assertRaises(ValueError):
                decode('next_si', 42, fixture(corrupt))

    def test_timeout_or_metadata(self):
        for i in (3, 7, 32, 36):
            with self.assertRaises(ValueError):
                decode('next_si', 42, fixture(lambda rows: rows[i].__setitem__(5, 0xdeadbeef)))
        for field in (6, 7):
            with self.assertRaises(ValueError):
                decode('next_si', 42, fixture(lambda rows: rows[-1].__setitem__(field, 1)))

    def test_kernel(self):
        symbols = '80000690 <probe_si>:\n80000a38 <probe_si_end>:\n'
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(KERNEL.count(POLL), 4)
        self.assertEqual(len(KERNEL), 234*4)
        self.assertEqual(check_image(symbols, rom), 0x80000690)
        for i in range(0x1290, len(rom), 4):
            rom[i+3] ^= 1
            with self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i+3] ^= 1
        for bad in (symbols*2, symbols.replace('a38', 'a34'), symbols.replace('690', '694')):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
