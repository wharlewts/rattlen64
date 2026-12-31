"""Fail-closed checks with synthetic fragments. No ROMs or binary required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from clocks import LIMIT, control, validate_clock
from replay_order import CASES, capture, digest, provenance, reference, stage_order


def namco():
    ptr = 0x80112320
    pc = 0x8008B8F4
    rows = [[34, 7, 0, 0x112324, ptr], [34, 8, 0, 0x112320, ptr],
            [31, 15, pc, LIMIT-1, LIMIT], [31, 16, pc+4, 1, 0],
            [30, 18, 0x8008B968, 0, 0]]
    ops = [dict(step=2), dict(step=3), dict(step=10, count=LIMIT, write=False, register="count")]
    return np.array(rows, dtype=np.uint32), ops


class Timing(unittest.TestCase):
    def test_epoch(self):
        ops = [dict(step=2, pc=0xA4000044, register="count", cycles=2, count=0, write=True),
               dict(step=3, pc=0xA4000048, register="compare", compare=0, write=True),
               dict(step=19, cycles=30, count=12, write=False, register="count"),
               dict(step=20, cycles=31, count=13, write=False, register="count")]
        rows = np.array([[50, 0, 0, 0, 0], [51, 10, 0, 26, 10]])
        validate_clock(rows, "pipeline", ops)
        for idx, field, value in [(0, "count", 1000), (1, "compare", 1), (2, "write", True),
                                  (2, "count", 13), (3, "count", 14)]:
            broken = [op.copy() for op in ops]
            broken[idx][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_clock(rows, "pipeline", broken)

    def test_bypass_boundary(self):
        rows, ops = namco()
        self.assertTrue(control(rows, "neutral", "pipeline", ops)["bypass"])
        for i, j, value in [(0, 4, 0), (1, 1, 12), (2, 4, LIMIT-1), (3, 3, 0), (4, 2, 0)]:
            bad = rows.copy()
            bad[i, j] = value
            with self.subTest(event=i), self.assertRaises(ValueError):
                control(bad, "neutral", "pipeline", ops)

    def test_intervening_link_writes(self):
        rows, ops = namco()
        link = 0x112320
        for tag, offset, step in [(34, 0, 9), (32, 7, 9), (33, 4, 11), (35, -4, 9)]:
            bad = np.insert(rows, 2, [tag, step, 0, link+offset, 0], axis=0)
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, "intervening"):
                control(bad, "neutral", "pipeline", ops)
        for offset in (-8, 8):
            adjacent = np.insert(rows, 2, [35, 9, 0, link+offset, 0], axis=0)
            self.assertTrue(control(adjacent, "neutral", "pipeline", ops)["bypass"])

    def test_compare_after_bypass(self):
        rows, ops = namco()
        with self.assertRaisesRegex(ValueError, "unexpected timer"):
            control(rows, "neutral", "pipeline", ops + [dict(step=21, write=True)])

    def test_reference(self):
        with self.assertRaisesRegex(ValueError, "control"):
            reference({}, {key: None for key in CASES if key != "control"})
        with self.assertRaisesRegex(ValueError, "observer"):
            reference({"generated_sha256": "0"*64}, CASES)

    def test_capture(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            raw = out / "case.raw"
            raw.write_bytes(b"test")
            log = out / "case.log"
            log.write_text("BOOT 8388608 1 63 1 false 512 1\n" + "STATE 1\n"*3 + "DONE\n")
            hashes = {p.name: digest(p) for p in (raw, log)}
            with self.assertRaisesRegex(ValueError, "mode"):
                capture("case", "half", out, hashes)
            raw.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "changed"):
                capture("case", "default", out, hashes)

    def test_observer_drift(self):
        with TemporaryDirectory() as tmp:
            build = Path(tmp) / "build"
            stage_order(build)
            observer = build / "tools/boot_trace/src/main.rt"
            observer.write_text(observer.read_text().replace("advance(n, pads, m);", ""))
            with self.assertRaisesRegex(ValueError, "source drift"):
                provenance(observer, build, Path(tmp))


if __name__ == "__main__":
    unittest.main()
