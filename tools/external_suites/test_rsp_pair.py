"""Synthetic Window 24 SP task controls."""

import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path

from rsp_pair import REGS, cases, export, prediction
from rtl_rsp import observed


class TaskPair(unittest.TestCase):
    def test_boundary(self):
        table = dict(cases())
        a, b = table["continuous"], table["restart"]
        self.assertEqual(a["dmem"], b["dmem"])
        self.assertEqual(
            a["imem"][:44] + struct.pack(">I", 13) + a["imem"][48:], b["imem"]
        )
        self.assertEqual(b["imem"][48:60].hex(), "c8002002c80120034a01001c")
        self.assertEqual(a["dmem"], table["dma"]["dmem"])
        self.assertEqual(a["imem"], table["dma"]["imem"])

    def test_discriminators(self):
        for i, (name, case) in enumerate(cases()):
            now = prediction(case, False)
            prior = prediction(case, True)
            self.assertEqual(
                [r for r in REGS if now[r] != prior[r]], ["lo"] if i < 10 else [], name
            )
            if i < 10:
                self.assertEqual(now["lo"], list(range(36, 52, 2)))
                self.assertEqual(
                    prior["lo"], list(range(12, 20)) if case["gap"] else [9] * 8
                )
            if name in ("mul_only", "vnull"):
                self.assertEqual(now["lo"], [0xAFFD] * 8)

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "tasks"
            export(out)
            table = json.loads((out / "tasks.json").read_text())
            self.assertEqual(len(table), 17)
            for name, entry in table.items():
                for key, size in (("imem", 160), ("dmem", 192)):
                    data = (out / f"{name}.{key}").read_bytes()
                    self.assertEqual(len(data), size)
                    self.assertEqual(
                        hashlib.sha256(data).hexdigest(), entry[key + "_sha256"]
                    )

    def test_missing_completion(self):
        stores = "".join(f"STORE {i:02X} FFFF {'0000' * 8}\n" for i in range(6, 12))
        valid = ": PAUSE\n" + stores + ": HALT"
        self.assertEqual(len(observed(valid, True, True)), 6)
        for log in (
            stores + ": HALT",
            ": PAUSE\n" + stores,
            valid.replace("FFFF", "FFFE", 1),
        ):
            with self.assertRaises(ValueError):
                observed(log, True, True)
