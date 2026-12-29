"""Regression checks for the standalone timing adapter and its controls."""
from pathlib import Path
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

import audit_pair
import check_vibank as check
import physical
import run
from vibank import GROUP, HEADER, KEYS, ORDER, contrast, decode_words
from vibank_study import decode_log, hardware, registered


def sample(delta=2400, legacy=False):
    words = HEADER.copy()
    for cpu, vi, miss in ORDER:
        if legacy:
            row = [vi << 20, 80, 232, 32768, 2048, 3, 0]
        else:
            total = 85000 + (delta if cpu == vi else 0) if miss else 18432
            row = [vi << 20, 80, 168 if miss else 110, total, 1024, 0, 0]
        words += row
    return words + [0] * 4


def block(words, checkpoint=False, detail=0):
    n = 64 if checkpoint else len(words)
    data = struct.pack(">3IQ7I", 0x4e363450, 1, 56 + 40*n, 42, 1, 8 << 20, n, 0,
                       n + 1, int(checkpoint), 0)
    for seq, ((cid, i), v) in enumerate(zip(KEYS[:n], words[:n], strict=True), 1):
        data += struct.pack(">8IQ", seq, cid, i, 0, 0, 0, v, detail, 42)
    data += b"END!"
    return data + struct.pack(">I", zlib.crc32(data))


def lines(prefix, b):
    return b"".join(prefix + b[i:i+32].hex().encode() + b"\n" for i in range(0, len(b), 32))


class VIBankTests(unittest.TestCase):
    def test_measurement_registration_is_local(self):
        before = (run.PLATFORM, run.GROUPS.copy(), run.EXPECTED.copy(), run.CHECKPOINTS.copy(),
                  physical.CHECKS.copy(), physical.cases)
        with self.assertRaisesRegex(RuntimeError, "cleanup"), registered():
            cases = physical.cases(GROUP, True)
            self.assertEqual([(row["id"], row["index"]) for row in cases], KEYS)
            self.assertEqual(len(cases), 124)
            self.assertTrue(all(row["detail_field"] == "reserved (zero)" for row in cases))
            with self.assertRaises(ValueError):
                physical.cases(GROUP, False)
            raise RuntimeError("cleanup")
        self.assertEqual((run.PLATFORM, run.GROUPS, run.EXPECTED, run.CHECKPOINTS,
                          physical.CHECKS, physical.cases), before)

    def test_discovery_transport(self):
        header = b"RATTLEN64_PIPELINE enabled\nRATTLEN64_WARM_PRIMER steps=500\n"
        footer = b"NEMU64_DONE reason=emux_exit steps=3000 end\n"
        checkpoint = lines(b"N64C ", block(sample(), True))
        final = lines(b"N64P ", block(sample()))
        with registered():
            normal = decode_log(header+checkpoint+final+footer, 42, True, False, True)
            silent = decode_log(header+final+footer, 42, True, True, True)
            self.assertEqual(normal, silent)
            self.assertFalse(normal["failures"])
            for ck, data in ((b"", final), (checkpoint, lines(b"N64P ", block(sample(), detail=1))),
                             (checkpoint, lines(b"N64P ", block(sample(1200))))):
                with self.assertRaises(ValueError):
                    decode_log(header+ck+data+footer, 42, True, False, True)
            with self.assertRaises(ValueError):
                decode_log(header+checkpoint+final+footer, 42, True, True, True)

    def test_entry_and_timing_guards(self):
        self.assertFalse(decode_words(sample(legacy=True), "default")["failures"])
        self.assertTrue(decode_words(sample(legacy=True), "pipeline")["failures"])
        self.assertTrue(decode_words(sample(), "default")["failures"])
        changes = [(i, 1) for i in range(8)] + [(i, 1) for i in range(120, 124)]
        for i in range(8, 120, 7):
            changes.extend((i+k, w) for k, w in enumerate((0, 78, 512, 11000, 2049, 1, 1)))
        for i, value in changes:
            words = sample()
            words[i] = value
            result = decode_words(words, "hardware")
            with self.subTest(i=i):
                self.assertTrue(result["failures"])
                self.assertEqual(contrast([result])[0]["verdict"], "invalid controls")

    def test_conservative_bounds(self):
        for d, expected in ((1300, "same slower"), (-1800, "other slower"), (0, "inside band")):
            trials = [decode_words(sample(d+x), "hardware") for x in (0, 10, -10)]
            for c in contrast(trials):
                self.assertEqual(c["verdict"], expected)
                self.assertEqual(c["paired"], [d, d+10, d-10])
                self.assertEqual(c["bounds"], [d-10, d+10])
        # Keep an outlier even if all three within-run differences are positive.
        words = sample()
        for i, (_, _, miss) in enumerate(ORDER):
            if miss:
                words[8 + i*7 + 3] += 3000
        trials = [decode_words(w, "hardware") for w in (sample(), words, sample())]
        for c in contrast(trials):
            self.assertEqual(c["paired"], [2400] * 3)
            self.assertEqual(c["bounds"], [-600, 5400])
            self.assertEqual(c["verdict"], "unresolved")

    def test_hardware_summary(self):
        args = SimpleNamespace(bundle=Path("bundle"), captures=[Path(str(i)) for i in range(6)],
                               reset="warm")
        for deltas in ([1300] * 6, [1300, 1301, 1302, -1300, -1301, -1302]):
            rows = [[(seq, cid, i, 0, 0, 0, w, 0)
                     for seq, ((cid, i), w) in enumerate(zip(KEYS, sample(d), strict=True), 1)]
                    for d in deltas]
            report = dict(discovery=True, frames=["720x240"] * 6, hashes=["normal", "silent"],
                          **audit_pair.compare_repeats(rows, True, True))
            with patch.object(audit_pair, "audit", return_value=report), patch.object(
                    audit_pair, "read", return_value=dict(commit="test", diff_sha256="test")):
                summary, failed = hardware(args)
                self.assertEqual(failed, len(set(deltas)) > 1)
                self.assertEqual(len(summary["samples"]), 6)
                for observer, group in (("normal", deltas[:3]), ("silent", deltas[3:])):
                    for result in summary[observer]:
                        self.assertEqual(result["paired"], group)
                report.get("runs", [report])[0]["digest"] = "wrong"
                with self.assertRaisesRegex(ValueError, "digest"):
                    hardware(args)

    def test_linked_words(self):
        labels = "800006a0 <probe_vibank>:\n80000a80 <vibank_loop>:\n80000b68 <probe_vibank_end>:\n"
        rom = bytearray(0x12a0) + check.KERNEL
        self.assertEqual(check.check_image(labels, rom), check.BASE)
        ops = struct.unpack(">44I", check.INTERVAL)
        self.assertEqual([i for i, w in enumerate(ops) if w >> 26 == 16], [8, 9, 10, 16, 17, 18])
        self.assertFalse(any(w >> 26 in (43, 47) for w in ops))
        vi_writes = [w & 0xffff for (w,) in struct.iter_unpack(">I", check.KERNEL)
                     if w >> 26 == 43 and w >> 21 & 31 == 16]
        self.assertEqual(vi_writes, [4, 4])
        for i in range(0x12a0, len(rom), 4):
            rom[i+3] ^= 1
            with self.subTest(pos=i), self.assertRaises(ValueError):
                check.check_image(labels, rom)
            rom[i+3] ^= 1
