"""Host-only controls. No cross compiler, boot image or console required."""
from hashlib import sha256
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import cop1_boundary as probe


class Cop1BoundaryTests(unittest.TestCase):
    def test_packet_order(self):
        for profile in probe.PROFILES:
            rows = list(probe.packets(profile))
            self.assertEqual(len(rows), 32)
            self.assertEqual([r[4] for r in rows], list(range(0x01000000, 0x01000004)) * 8)
            if profile == "mulraw":
                self.assertEqual(rows[0][:4], (0x80100000, 0, 0x3FEFFFFF, 0xFFFFFFFF))
                self.assertEqual(rows[4][:4], rows[0][2:4] + rows[0][:2])
                self.assertEqual(rows[8][2:4], (0x3FF00000, 0))
                self.assertEqual(rows[16][:2], (0x00100000, 0))
            else:
                self.assertEqual(rows[4][:4], (0xC1E00000, 1, 0xDEADBEEF, 0))
                self.assertEqual(rows[-1][:2], (0xC1DFFFFF, 0xFFFFFFFF))

    def test_all_twenty_words_and_position(self):
        code = bytes.fromhex("""
            44c6f800 00000000 00000000 d4800000 c4840008 00000000 00000000 46200124
            00000000 00000000 e4a40000 4448f800 00000000 00000000 aca80008 44c0f800
            00000000 00000000 03e00008 00000000""")
        table = b"".join(struct.pack(">5I", *row) for row in probe.packets("cvtwd"))
        data = bytes(0x290) + code + table
        probe.check_payload("cvtwd", data)
        for i in range(20):
            changed = bytearray(data)
            changed[0x290 + 4*i] ^= 1
            with self.subTest(word=i), self.assertRaisesRegex(ValueError, "instruction"):
                probe.check_payload("cvtwd", changed)
        for bad in (b"\0" + data, data + code, data[:-1], data + table):
            with self.assertRaises(ValueError):
                probe.check_payload("cvtwd", bad)

    def test_elf_segment(self):
        blob = probe.wrap(b"test")
        self.assertEqual(blob[:7], b"\x7fELF\x01\x02\x01")
        self.assertEqual(struct.unpack_from(">2I", blob, 24), (0x80000400, 0x40))
        self.assertEqual(struct.unpack_from(">8I", blob, 64),
                         (1, 96, 0x80000400, 0x80000400, 4, 4, 7, 16))
        self.assertEqual(blob[96:], b"test")
        for bad in (b"", bytes(0x10000 - 0x1960 + 1)):
            with self.assertRaises(ValueError):
                probe.wrap(bad)

    def test_both_ipl3_ranges_are_pinned(self):
        first, second = b"a" * 0xFC0, b"b" * 0x900
        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(probe, "STAGE1", sha256(first).hexdigest()),
              patch.object(probe, "STAGE2", sha256(second).hexdigest())):
            src = Path(tmp) / "stages"
            source = bytes(64) + first + second
            src.write_bytes(source)
            self.assertEqual(probe.stages(src), (first, second))
            for offset in (0x40, 0xFFF, 0x1000, 0x18FF):
                changed = bytearray(source)
                changed[offset] ^= 1
                src.write_bytes(changed)
                with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, "boot image"):
                    probe.stages(src)
