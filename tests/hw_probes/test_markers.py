"""Paired SI markers, including control failures and crossed warm inputs."""
from hashlib import sha256
import struct
import unittest

import check_markdma
import check_marker
import markdma
import marker
from marker_study import conditional, inspect, score
from physical import build_pair
from run import decode
from test_run import session


PROFILES = (
    ("next_marker", marker, check_marker, 1510, 30, 0x00275480),
    ("next_markdma", markdma, check_markdma, 1520, 36, 0x0027a9c0),
)


def stream(module, words, discovery):
    def replace(rows):
        rows[:] = [[seq, *k, 0, 0, 0, words[k], v, 42] if discovery else
                   [seq, *k, 0, words[k], words[k], 0, 0, 42]
                   for seq, (k, v) in enumerate(module.EXPECTED.items(), 1)]
    return session(replace)


def marked(module, prior):
    base = module.GROUP[0]
    words = module.EXPECTED.copy()
    for i in (2, 5):
        words[base, i] = words[base + 2, 8] ^ prior
    return words


class MarkerTests(unittest.TestCase):
    def test_fixtures(self):
        for group, module, _, base, count, mark in PROFILES:
            self.assertEqual(len(module.EXPECTED), count)
            self.assertEqual(module.EXPECTED[base + 2, 11], mark)
            self.assertEqual(decode(group, 42, stream(module, module.EXPECTED, False))[0], 100)
            for fixture in (None, "sticky", "pak", "both"):
                words = {k: module.predicted(*k, w, fixture) for k, w in module.EXPECTED.items()}
                self.assertEqual(decode(group, 42, stream(module, words, True), discovery=True,
                                        fixture=fixture)[0], 100)
                changed = [k for k in words if words[k] != module.EXPECTED[k]]
                total = 12 if fixture in ("sticky", "both") else 0
                if base == 1520 and fixture in ("pak", "both"):
                    total += 1
                    self.assertEqual(words[1521, 11], 0x050001fe)
                self.assertEqual(len(changed), total)
                info = inspect(group, words, mark)
                self.assertEqual(info["entry"], [mark, mark])
                self.assertEqual(info["outcome"], "matched")
                self.assertEqual(info["changes"], [])
            with self.assertRaisesRegex(ValueError, "controller state"):
                build_pair(group, None, None, None)

    def test_readback_required(self):
        for group, module, _, base, _, mark in PROFILES:
            for index in (0, 3, 8, 11):
                words = module.EXPECTED.copy()
                words[base + 2, index] = 0
                info = inspect(group, words, mark)
                self.assertEqual(info["outcome"], "bad-readback")
                self.assertIsNone(info["observed_marker"])
            words = marked(module, 0)
            self.assertEqual(inspect(group, words, mark)["outcome"], "zero")
            words[base, 5] ^= 8
            self.assertEqual(inspect(group, words, mark)["outcome"], "changed-within-entry")
            for index in (0, 2, 6):
                words = {k: v if k < (base + 1, index) else 0xdeadbeef
                         for k, v in module.EXPECTED.items()}
                info = inspect(group, words, mark)
                self.assertEqual(info["timeout_at"], f"{base+1}.{index}")
                self.assertIsNone(info["observed_marker"])

    def test_chronology(self):
        rows, blocks, outputs = [], {}, {}
        prior = None
        for n in range(12):
            group, module, _, base, _, mark = PROFILES[n % 2]
            words = marked(module, prior or 0)
            delta = [[*k, module.EXPECTED[k], v] for k, v in words.items() if module.EXPECTED[k] != v]
            digest = sha256(b"".join(v.to_bytes(4, "big") for v in words.values())).hexdigest()
            outputs[digest] = delta
            rows.append(dict(block=group, group=group))
            block = blocks.setdefault(group, dict(group=group, runs=[]))
            block["runs"].append(dict(digest=digest, unresolved=len(delta)))
            prior = mark
        report = dict(reset="warm", blocks=blocks, outputs=outputs)
        runs = score(rows, report)
        self.assertEqual(runs[0]["outcome"], "unprimed")
        for run in runs[1:]:
            self.assertEqual(run["outcome"], "matched")
            self.assertEqual(run["unresolved"], 2)
            self.assertEqual(run["conditional"]["default"], [])
        rows.insert(5, dict(block="other", group="next_si"))
        self.assertEqual(score(rows, report)[5]["outcome"], "unprimed")
        report["reset"] = "cold"
        with self.assertRaisesRegex(ValueError, "warm"):
            score(rows, report)

    def test_mismatched_predictions(self):
        for group, module, _, base, _, mark in PROFILES:
            words = marked(module, mark)
            result = conditional(group, words, 0, module.EXPECTED)
            self.assertEqual(result["default"], [f"{base}.2", f"{base}.5"])
            for key in words:
                words[key] ^= 1
                for discovery in (False, True):
                    with self.subTest(key=key, discovery=discovery), self.assertRaises(ValueError):
                        decode(group, 42, stream(module, words, discovery), discovery=discovery)
                words[key] ^= 1

    def test_instructions(self):
        for group, _, checker, _, _, _ in PROFILES:
            kernel = checker.KERNEL
            dma = int(group == "next_markdma")
            self.assertEqual(kernel.count(check_marker.SEND), dma)
            self.assertEqual(kernel.count(check_marker.RECEIVE), dma)
            self.assertEqual(kernel.count(check_marker.IDLE), 3)
            end = 0x80000690 + len(kernel)
            main = end - 24
            symbols = (f"80000690 <probe_mark>:\n{main:08x} <probe_main>:\n"
                       f"{end:08x} <probe_mark_end>:\n80002000 <marker_main>:\n")
            rom = bytearray(0x1290) + kernel + struct.pack(">II", 0x08000800, 0)
            struct.pack_into(">I", rom, 0x1254, 0x0c000000 | (main & 0xffff) >> 2)
            self.assertEqual(checker.check_image(symbols, rom), 0x80000690)
            for pos in [0x1254, 0x1258, *range(0x1290, len(rom), 4)]:
                rom[pos + 3] ^= 1
                with self.subTest(group=group, pos=pos), self.assertRaises(ValueError):
                    checker.check_image(symbols, rom)
                rom[pos + 3] ^= 1
