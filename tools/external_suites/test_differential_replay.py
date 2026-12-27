import csv
from pathlib import Path
import struct
import unittest
import zlib

from differential_replay import digest, schema
from timer_prefix import decode


class DifferentialReplay(unittest.TestCase):
    def test_boot_and_identity(self):
        nonce = b"12345678"
        records = schema(313)
        data = struct.pack(">III8s7I", 0x4E363450, 1, 376, nonce, 1, 8388608, 8, 0, 9, 0, 0)
        for seq, (case, index, value) in enumerate(records, 1):
            data += struct.pack(">8I8s", seq, case, index, 0, value, value, seq, 2, nonce)
        data += b"END!"
        data += struct.pack(">I", zlib.crc32(data))
        rows = decode(data, nonce, warm=True, records=records)
        self.assertEqual(rows, [(i, 2) for i in range(1, 9)])
        self.assertNotEqual(digest(rows), digest(rows[::-1]))
        for warm, case in ((False, 313), (True, 310), (True, 317)):
            with self.assertRaises(ValueError):
                decode(data, nonce, warm=warm, records=schema(case))

    def test_inventory(self):
        root = Path(__file__).resolve().parents[2] / "docs/validation"
        for window, count in [(22, 14), (23, 21)]:
            with (root / f"window{window}.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), count)
            self.assertEqual(len({r["layout"] for r in rows}), count)
            self.assertEqual(len({r["rom_sha256"] for r in rows}), count)
            for row in rows:
                self.assertEqual(len(schema(int(row["case"]))), 92 if window == 22 else 8)
                for key, value in row.items():
                    if key not in ("layout", "case"):
                        self.assertRegex(value, r"^[0-9a-f]{64}$")
