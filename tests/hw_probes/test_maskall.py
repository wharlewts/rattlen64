"""Independent six-lane enumeration and competing command priority rules."""
import unittest

from check_maskall import BASE, KERNEL, check_image
from maskall import EXPECTED, GROUP, STARTS, apply, commands, diagnose, raw, success, unpack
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


def sparse(mask):
    word = 0
    values = []
    for _ in range(64):
        values.append(word)
        word = (word - mask) & mask
    return values


class MaskAllTests(unittest.TestCase):
    def test_raw_controls(self):
        self.assertEqual(GROUP, (2200, 2201, [4] + [15]*4 + [8]*8))
        steps, rows = decode("next_maskall", 42, fixture())
        self.assertEqual((steps, len(rows)), (100, 128))
        for cid, initial in enumerate((0, 63, 21, 42), 2201):
            fields = [unpack(row[5]) for row in rows if row[1] == cid]
            self.assertEqual([v["initial"] for v in fields], [initial]*15)
            self.assertEqual([v["command"] for v in fields], commands(initial))
            expected = [0, 63] + [initial]*7 + [initial ^ 63 ^ (1 << bit) for bit in range(6)]
            for name in ("first", "repeated"):
                self.assertEqual([v[name] for v in fields], expected)
        report = diagnose(EXPECTED)
        self.assertEqual(report["errors"], 0)
        self.assertEqual(report["raw_errors"], {"keep": 0, "set": 27, "clear": 27})

    def test_all_states_and_commands(self):
        evens, odds = sparse(0x555), sparse(0xAAA)
        self.assertEqual({a | b for a in evens for b in odds}, set(range(4096)))
        self.assertEqual([apply(0, 0x555 + v) for v in evens], list(range(64)))
        for start in range(64):
            total = 0
            for clear, ev in enumerate(evens):
                for enable, odd in enumerate(odds):
                    actual = apply(start, ev | odd)
                    result = start ^ ((enable ^ start) & (enable ^ clear))
                    if actual != result:
                        self.fail((start, clear, enable, result, actual))
                    total += actual
            self.assertEqual(success(start), 4096 << 18 | total)

    def test_opposite_priorities_fail_on_63_states(self):
        for rule in ("set", "clear"):
            words = EXPECTED.copy()
            # Of eight input/command triples for a single lane, only one
            # would disagree with preservation. Seven per lane agree.
            words[2200, 3] = 64*4096 - 7**6
            for cid, mask in enumerate(STARTS, 2201):
                for index, cmd in enumerate(commands(mask)):
                    words[cid, index] = raw(mask, cmd, rule)
            for mask in range(64):
                differing = mask ^ (63 if rule == "set" else 0)
                if differing:
                    bit = differing & -differing
                    cmd = 3 * bit * bit
                    words[2205+mask//8, mask%8] = 0x80000000 | raw(mask, cmd, rule)
            report = diagnose(words)
            self.assertEqual(report["errors"], 144495)
            self.assertEqual(len(report["first_by_state"]), 63)
            self.assertEqual(report["raw_errors"][rule], 0)
            self.assertEqual(sum(v != EXPECTED[k] for k, v in words.items()), 91)

    def test_reject_false_success_and_bad_counts(self):
        for key, wrong in [((2200, 3), 1), ((2205, 0), 0), ((2200, 1), 0x34000001),
                           ((2205, 0), 0x80000000 | raw(0, 3))]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                diagnose({**EXPECTED, key: wrong})
        for index in range(128):
            with self.subTest(record=index), self.assertRaises(ValueError):
                decode("next_maskall", 42, fixture(index))

    def test_reject_bad_symbols_and_every_changed_word(self):
        symbols = "80000690 <probe_maskall>:\n80000a48 <probe_maskall_end>:\n"
        rom = bytearray(0x1290) + KERNEL
        self.assertEqual(check_image(symbols, rom), BASE)
        for i in range(0x1290, len(rom), 4):
            rom[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                check_image(symbols, rom)
            rom[i] ^= 1
        for bad in ("", symbols*2, symbols.replace("690", "694"), symbols.replace("a48", "a4c")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
