"""Offline control, measurement and linked-word mutations."""
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import audit_pair
import check_vidark as check
import physical
import run
import vibank_study as bank
from vidark import DARK, HEADER, ORDER, contrast, decode_words
from vidark_study import registered


def sample(active=3200, blank=0, offset=0, legacy=False):
    words = HEADER.copy()
    for cpu, screen, miss, dark in ORDER:
        ctrl = 0x20c if dark else 0x20e
        end = 168 if miss else 110
        delta = (blank if dark else active) if cpu == screen else 0
        total = 85000 + offset + delta if miss else 18432
        counts = [32768, 2048, 3] if legacy else [total, 1024, 0]
        words += [screen << 20, ctrl << 10 | 80, 0x20e << 20 | ctrl << 10 | end, *counts, 0]
    return words + [0] * 4


class VIDarkTests(unittest.TestCase):
    def test_scope_and_cleanup(self):
        old = (physical.cases, physical.CHECKS.copy(), run.PLATFORM, run.GROUPS.copy(),
               run.CHECKPOINTS.copy(), run.EXPECTED.copy(), bank.decode_words, bank.contrast)
        with self.assertRaisesRegex(RuntimeError, "cleanup"), registered():
            rows = physical.cases(DARK.group, True)
            self.assertEqual([(r["id"], r["index"]) for r in rows], DARK.keys)
            self.assertEqual(len(rows), 124)
            self.assertTrue(all("vidark_study.py model" in r["replay_cmd"] for r in rows))
            self.assertIs(physical.CHECKS[DARK.group], check)
            self.assertIs(bank.decode_words, decode_words)
            self.assertIs(bank.contrast, contrast)
            with self.assertRaises(ValueError):
                physical.cases(DARK.group, False)
            raise RuntimeError("cleanup")
        self.assertEqual(old, (physical.cases, physical.CHECKS, run.PLATFORM, run.GROUPS,
                               run.CHECKPOINTS, run.EXPECTED, bank.decode_words, bank.contrast))

    def test_controls(self):
        self.assertFalse(decode_words(sample(legacy=True), "default")["failures"])
        self.assertTrue(decode_words(sample(legacy=True), "hardware")["failures"])
        self.assertTrue(decode_words(sample(), "default")["failures"])
        self.assertFalse(decode_words(sample(), "pipeline")["failures"])
        flips = [(i, 1) for i in (*range(8), *range(120, 124))]
        for i in range(8, 120, 7):
            for j, mask in ((0, 0x100000), (1, 2), (1, 2<<10), (2, 1), (2, 512),
                            (2, 2<<10), (2, 2<<20), (2, 1<<31), (3, 1<<24),
                            (4, 2048), (5, 1), (6, 1)):
                flips.append((i+j, mask))
        for pos, mask in flips:
            words = sample()
            words[pos] ^= mask
            with self.subTest(pos=pos, mask=mask):
                row = decode_words(words, "hardware")
                self.assertTrue(row["failures"])
                self.assertEqual(contrast([row])[0]["active"]["verdict"], "invalid controls")

    def test_alternatives_and_drift(self):
        for active, blank, expected in ((3200, 0, "positive"), (3200, 3100, "inside band"),
                                        (0, 0, "inside band"), (0, 3200, "negative")):
            rows = [decode_words(sample(active, blank, offset), "hardware") for offset in (-10,0,10)]
            delta = active - blank
            for c in contrast(rows):
                self.assertEqual(c["interaction"]["verdict"], expected)
                self.assertEqual(c["interaction"]["paired"], [delta]*3)
                self.assertEqual(c["interaction"]["bounds"], [delta-40, delta+40])
        rows = [decode_words(sample(offset=x), "hardware") for x in (0, 2500, 0)]
        for c in contrast(rows):
            self.assertEqual(c["interaction"]["paired"], [3200]*3)
            self.assertEqual(c["interaction"]["verdict"], "unresolved")

    def test_audit_adapter(self):
        args = SimpleNamespace(bundle=Path("bundle"), reset="warm", captures=[Path(str(i)) for i in range(6)])
        deltas = [3200, 3201, 3202, 0, 1, 2]
        rows = [[(seq, cid, i, 0, 0, 0, w, 0) for seq, ((cid, i), w) in
                 enumerate(zip(DARK.keys, sample(active=d), strict=True), 1)] for d in deltas]
        report = dict(discovery=True, frames=["720x240"]*6, hashes=["a","b"],
                      **audit_pair.compare_repeats(rows, True, True))
        with registered(), patch.object(audit_pair, "audit", return_value=report), patch.object(
                audit_pair, "read", return_value=dict(commit="test", diff_sha256="test")):
            out, failed = bank.hardware(args, DARK)
            self.assertTrue(failed)
            for observer, ds in (("normal", deltas[:3]), ("silent", deltas[3:])):
                for cpu, cases in enumerate(([2523,2526,2524,2525], [2534,2531,2533,2532])):
                    row = out[observer][cpu]
                    self.assertEqual(row["cases"], cases)
                    self.assertEqual(row["interaction"]["paired"], ds)
            report["runs"][5]["digest"] = "bad"
            with self.assertRaisesRegex(ValueError, "digest"):
                bank.hardware(args, DARK)

    def test_machine_words(self):
        labels = "800006a0 <probe_vidark>:\n80000a80 <vidark_loop>:\n80000c14 <probe_vidark_end>:\n"
        rom = bytearray(0x12a0) + check.KERNEL
        self.assertEqual(check.check_image(labels, rom), check.BASE)
        writes = [w & 0xffff for (w,) in struct.iter_unpack(">I", check.KERNEL)
                  if w >> 26 == 43 and w >> 21 & 31 == 16]
        self.assertEqual(writes, [4, 0, 0, 0, 4])
        self.assertEqual(rom[0x1680:0x1730], check.INTERVAL)
        for pos in range(0x12a0, len(rom), 4):
            rom[pos+3] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                check.check_image(labels, rom)
            rom[pos+3] ^= 1
