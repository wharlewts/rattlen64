"""Negative controls for the repeated channel 0 SI study."""
import struct
import unittest

from audit_pair import summarize
from check_retained import BASE, ENTRY, IDLE, KERNEL, check_image
from physical import build_pair
from retained import EXPECTED, GROUP, STATUS, WORDS, predicted
from retained_study import FIXTURES, compare, digest, prediction
from run import decode
from test_run import session


def output(words, discovery=False):
    return [[seq, *key, 0, 0, 0, words[key], baseline, 42] if discovery else
            [seq, *key, 0, words[key], words[key], 0, 0, 42]
            for seq, (key, baseline) in enumerate(EXPECTED.items(), 1)]


def stream(rows):
    return session(lambda values: values.__setitem__(slice(None), rows))


class RetainedTests(unittest.TestCase):
    def test_four_initial_conditions(self):
        self.assertEqual(GROUP, (1500, 1501, [9, 14, 14, 14, 14, 4]))
        models = {f or "default": prediction(f) for f in FIXTURES}
        self.assertEqual(len(set(map(digest, models.values()))), 4)
        for fixture, counts in zip(FIXTURES, ((0, 2, 22, 24), (2, 0, 24, 22),
                                             (22, 24, 0, 2), (24, 22, 2, 0))):
            words = prediction(fixture)
            rows = output(words, True)
            self.assertEqual(decode("next_retained", 42, stream(rows), discovery=True,
                                    fixture=fixture)[0], 100)
            report = compare(summarize(rows, True), models)
            self.assertEqual(tuple(map(len, report["differences"].values())), counts)
            self.assertEqual(report["missing"], 0)
            self.assertFalse(report["transitions"])
            flag = 8 if fixture in ("both", "sticky") else 0
            accessory = 1 if fixture in ("both", "pak") else 2
            self.assertEqual(report["entry_status"], flag)
            self.assertEqual(report["info"], [0x050000fe | accessory << 8] * 2)
            for case in range(1501, 1505):
                packet = [words[case, i] for i in range(14)]
                self.assertEqual(packet[:8], [0x1000 | flag, 2, flag, 0] * 2)
                self.assertEqual(packet[11:], [0, 0x1122, 0x3344])
                if case % 2 == 0:
                    self.assertEqual(packet[8:11], [0xff010401, 0, 0xfe000000])
        with self.assertRaises(ValueError):
            predicted(1500, 1, 0, "unknown")
        with self.assertRaisesRegex(ValueError, "controller state"):
            build_pair("next_retained", None, None, None)

    def test_transitions_and_timeouts(self):
        models = {"both": prediction("both")}
        words = models["both"].copy()
        words[1501, 2] = 0
        report = compare(summarize(output(words, True), True), models)
        self.assertEqual(report["transitions"], ["1501.2", "1501.4"])
        self.assertEqual(report["differences"]["both"], ["1501.2"])
        waits = [(1500, 5)] + [(cid, i) for cid in range(1501, 1505) for i in (0, 4)]
        for key in waits:
            words = {k: v if k < key else 0xdeadbeef for k, v in EXPECTED.items()}
            report = compare(summarize(output(words, True), True), models)
            self.assertEqual(report["timeout_at"], "%d.%d" % key)
            self.assertEqual(report["missing"], len(EXPECTED) - list(EXPECTED).index(key))
            self.assertFalse(report["transitions"])
            words[1505, 3] = 0
            with self.assertRaisesRegex(ValueError, "timeout"):
                compare(summarize(output(words, True), True), models)

    def test_corrupt_words(self):
        self.assertEqual(len(STATUS), 22)
        self.assertEqual(WORDS[1500], (0x53495231,) + (0,) * 8)
        self.assertEqual(decode("next_retained", 42, stream(output(EXPECTED)))[0], 100)
        for key in EXPECTED:
            words = EXPECTED.copy()
            words[key] ^= 1
            for discovery in (True, False):
                with self.subTest(key=key, discovery=discovery), self.assertRaises(ValueError):
                    decode("next_retained", 42, stream(output(words, discovery)), discovery=discovery)

    def test_emitted_words(self):
        end = BASE + len(KERNEL)
        main = end - len(ENTRY)
        driver = 0x80002000
        labels = (f"{BASE:08x} <probe_retained>:\n{main:08x} <probe_main>:\n"
                  f"{end:08x} <probe_retained_end>:\n{driver:08x} <retained_main>:\n")
        start = 0x1000 + BASE - 0x80000400
        rom = bytearray(start) + KERNEL + struct.pack(">II", 0x08000800, 0)
        struct.pack_into(">I", rom, 0x1254, 0x0c000370)
        self.assertEqual(KERNEL.count(IDLE), 9)
        self.assertEqual(check_image(labels, rom), BASE)
        for pos in [0x1254, 0x1258, *range(start, len(rom), 4)]:
            rom[pos + 3] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check_image(labels, rom)
            rom[pos + 3] ^= 1
        for bad in (labels + labels, labels.replace("80002000", "80002004"),
                    labels.replace("probe_main", "missing")):
            with self.assertRaises(ValueError):
                check_image(bad, rom)
