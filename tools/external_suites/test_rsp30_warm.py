"""Preserve independent measured outputs and the exact SP inputs."""

import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path

import rsp_interlock
import rsp_rows
import rsp_tail


def load():
    return json.loads(Path(__file__).with_name("rsp30_warm.json").read_text())


class WarmControls(unittest.TestCase):
    def test_input_identity(self):
        captures = load()
        ids = set()
        with tempfile.TemporaryDirectory() as d:
            for profile, entry in captures.items():
                out = Path(d) / profile
                if profile == "reservedrows":
                    rsp_rows.export(out)
                elif profile == "tailops":
                    rsp_tail.export(out)
                else:
                    rsp_interlock.export(out, rsp_interlock.GROUPS[profile])
                self.assertEqual(
                    list(entry["rows"]),
                    list(json.loads((out / "tasks.json").read_text())),
                )
                for name, row in entry["rows"].items():
                    self.assertNotIn(row["id"], ids)
                    ids.add(row["id"])
                    for memory in ("imem", "dmem"):
                        data = (out / f"{name}.{memory}").read_bytes()
                        self.assertEqual(hashlib.sha256(data).hexdigest(), row[memory])
                    self.assertEqual(
                        len(bytes.fromhex(row["lanes"])),
                        16 if profile == "reservedrows" else 96,
                    )
        self.assertEqual(len(ids), 104)

    def test_full_sequence(self):
        data = load()["reservedrows"]["rows"]
        for base in range(56, 60):
            for name, op, _, _, _, now, table in rsp_rows.rows(base):
                lo = list(struct.unpack(">8H", bytes.fromhex(data[name]["lanes"])))
                self.assertEqual(lo == now, op < 60 or op == 63)
                self.assertEqual(lo == table, op != 63)
                if op == 63:
                    self.assertEqual(lo[0], 0xFFDC)

    def test_task_restart(self):
        data = load()["tailops"]["rows"]
        for name, task in rsp_tail.programs():
            expected = rsp_tail.expected(task, "delayed")
            self.assertEqual(
                bytes.fromhex(data[name]["lanes"]),
                b"".join(map(rsp_tail.vector, expected.values())),
            )

    def test_following_instruction(self):
        data = load()
        old = [9] * 8
        single = list(range(12, 20))
        now = list(range(36, 52, 2))
        families = {
            "insorder": [old, old, single, now, old, old, old, old, old],
            "insflags": [
                now,
                now,
                now,
                [21] * 8,
                now,
                old,
                old,
                old,
                list(range(43, 51)),
            ],
            "insafter": [old] * 9,
            "insread": [now, old, old, now, old, now, old, old, old],
            "insalias": [old, now, old, old, old, old, old, now, now],
            "insports": [old, old, old, old, now, [16] * 8, now, now, old],
        }
        for group, expected in families.items():
            observed = [
                list(struct.unpack(">8H", bytes.fromhex(r["lanes"])[-16:]))
                for r in data[group]["rows"].values()
            ]
            self.assertEqual(observed, expected, group)

    def test_prospective_holdout(self):
        rows = load()["inshold"]["rows"]
        for row, first, stride in zip(
            rows.values(),
            (160, 160, 22, 22, 22, 33, 160, 160, 22),
            (2, 2, 0, 0, 0, 1, 2, 2, 0),
            strict=True,
        ):
            raw = bytes.fromhex(row["lanes"])
            self.assertEqual(
                list(struct.unpack(">8H", raw[-16:])),
                [first + i * stride for i in range(8)],
            )
