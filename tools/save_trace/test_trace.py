"""Synthetic checks. Set SAVE_TRACE_RUNNER for the mixed PI transfer case."""
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import unittest

from tools.save_trace.check import compare, transaction
from tools.save_trace.stage import edit, stage


class SaveTrace(unittest.TestCase):
    def test_transport(self):
        self.assertEqual(transaction("SAVE 1 8 1 134283264 4 3774873600 0 7"), 1)
        for line in ("SAVE 1 8 1 134283264 1 256 0 7",
                     "SAVE 1 8 1 268435456 4 0 0 7",
                     "SAVE 1 8 4 134283264 4 0 0 7",
                     "DMA 2 12 1 134217728 16 7 7 0 134217736 24 12",
                     "DMA 2 12 1 134217728 16 7 7 0 134217734 24 12 13"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                transaction(line)

    def test_truncation_and_mutation(self):
        raw = (b"SAVE 1 8 1 134283264 4 3774873600 0 7\n"
               b"DMA 2 12 1 134217728 16 7 7 0 134217736 24 12 13\n"
               b"USE 2 12 0 0 0 0 0 0 0 0\nEND\n")
        for pattern, error in ((raw, "incomplete"), (raw.replace(b"END", b"X"), "changed"),
                               (raw.replace(b"USE 2", b"USE 3"), "broken")):
            with self.assertRaisesRegex(ValueError, error):
                compare(b"END\n", pattern)

    @unittest.skipUnless(os.environ.get("SAVE_TRACE_RUNNER"), "set SAVE_TRACE_RUNNER to instrumented C1")
    def test_doubleword_mixed_domain_rejected(self):
        # SD zero,8(t0) starts RD_LEN then WR_LEN. The first DMA advances
        # 07FFFFFE by two into Domain 2, so pre-step filtering would miss it.
        code = [0x3C08A460, 0x3C0907FF, 0x3529FFFE, 0xAD090004, 0xFD000008]
        data = bytearray(4096)
        struct.pack_into(">I", data, 0, 0x80371240)
        struct.pack_into(">5I", data, 64, *code)
        with TemporaryDirectory() as tmp:
            rom, pad = Path(tmp) / "rom", Path(tmp) / "pad"
            rom.write_bytes(data)
            pad.write_bytes(b"")
            raw = subprocess.check_output([os.environ["SAVE_TRACE_RUNNER"], "--c1",
                                           rom, pad, "8", "1", "4"], timeout=30)
        self.assertEqual(raw.splitlines().count(b"AMBIGUOUS_PI 5"), 1)
        self.assertNotIn(b"DMA ", raw)
        self.assertEqual(raw.splitlines()[-1].split()[8], b"2")
        with self.assertRaisesRegex(ValueError, "multiple PI transfers"):
            compare(raw.replace(b"AMBIGUOUS_PI 5\n", b""), raw)

    def test_closed_staging(self):
        with self.assertRaises(ValueError):
            stage(Path(__file__).resolve().parent / "scratch")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "source"
            path.write_text("repeated repeated")
            for anchor in ("absent", "repeated"):
                with self.assertRaises(ValueError):
                    edit(path, anchor, "change")
            self.assertEqual(path.read_text(), "repeated repeated")
