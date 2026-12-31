"""Private inputs are unnecessary for the parser and negative controls."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np

from replay import CASES, check_identity, playback, score, source_hash, stage, unique
from timeline import buttons, pulse, snapshots, witness


def sample():
    tail = [f"TAIL {i} 80000400" for i in range(19_999_992, 20_000_001)]
    return ["BOOT 8388608 1 63 1", *tail,
            "STATE 20000000 80000400 12 0 0 0 0 00000000",
            "FRAME 30000000 60 ABCDEF00", "LAST 1000000000 110 12345678",
            "STATE 1000000000 80000500 110 1 1 4 0 00000000",
            "COUNTS 0 0 1 false", "PULSE false 0", "DONE"]


class TestWait(unittest.TestCase):
    def test_no_poll_no_playback(self):
        self.assertFalse(playback(0, dict(starts=8, sampled=0)))
        self.assertFalse(playback(3, dict(starts=0, sampled=0)))
        self.assertTrue(playback(3, dict(starts=1, sampled=0)))

    def test_response(self):
        self.assertEqual(buttons(bytes.fromhex("FF01040110000000")), 0x10000000)
        self.assertEqual(buttons(bytes.fromhex("01040100000000")), 0)
        for line in ("FF010300050002FF", "010401100000", "01840110000000", "0001040110000000"):
            self.assertIsNone(buttons(bytes.fromhex(line)))

    def test_pulse_edges(self):
        for step in (3999999, 4500000, 5999999):
            self.assertEqual(pulse(step), 0)
        for step in (4000000, 4499999, 6000000):
            self.assertEqual(pulse(step), 0x10000000)

    def test_control_and_thresholds(self):
        self.assertTrue(score("control", sample(), 0)["clean"])
        self.assertTrue(score("control", sample(), 0)["strict"])
        lines = sample()
        lines[-3] = "COUNTS 0 0 1000001 false"
        self.assertFalse(score("control", lines, 0)["clean"])
        self.assertTrue(score("control", lines, 0)["strict"])
        lines[-4] = lines[-4].replace("110 1 1", "110 0 1")
        with self.assertRaisesRegex(ValueError, "activity"):
            score("control", lines, 0)

    def test_bad_telemetry(self):
        for index, text in [(-3, "COUNTS 0 1 0 false"), (-2, "PULSE true 0"),
                            (-2, "PULSE false 01"), (-1, ""), (11, "FRAME 30000000 61 ABCDEF00")]:
            lines = sample()
            lines[index] = text
            with self.assertRaises(ValueError):
                score("control", lines, 0)

    def test_lost_or_corrupt_event(self):
        expected = [(35, 13, 0x80089800, 0x04400010, 0)]
        data = np.array([[13, 35, 0x80089800, 0x04400010, 0]], dtype=">u4")
        witness(data, 35, 36, expected)
        for bad in (data[:0], np.repeat(data, 2, axis=0), data ^ 1):
            with self.assertRaises(ValueError):
                witness(bad, 35, 36, expected)

    def test_split_irq(self):
        data = np.array([[tag, 5, 12, 0, 0] for tag in range(20, 25)], dtype=">u4")
        self.assertEqual(snapshots(data)[0].step, 5)
        data[1, 1] = 6
        with self.assertRaisesRegex(ValueError, "split snapshot"):
            snapshots(data)

    def test_identity(self):
        identity = {"crates_sha256": "a" * 64}
        report = dict(**identity, rows=dict.fromkeys(CASES))
        check_identity(report, identity)
        with self.assertRaises(ValueError):
            check_identity(dict(report, crates_sha256="b" * 64), identity)
        del report["rows"]["start"]
        with self.assertRaises(ValueError):
            check_identity(report, identity)
        with self.assertRaises(ValueError):
            json.loads('{"start":0,"start":0}', object_pairs_hook=unique)

    def test_prepared_source_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = SimpleNamespace(out=Path(tmp) / "run", build=Path(tmp) / "build")
            stage(args.build)
            source_hash(args)
            (args.build / "tools/boot_trace/src/main.rt").write_text("")
            with self.assertRaisesRegex(ValueError, "source drift"):
                source_hash(args)


class TestPollBoundary(unittest.TestCase):
    @staticmethod
    def capture():
        # No snapshot when VI advances to 1 under an already-pending MI source.
        records = []
        for step, vi, count, pc in [(1, 0, 0, 0), (20000000, 1, 1, 0x80000400),
                                     (10**9, 110, 1, 0x80000500)]:
            for tag, (a, b) in enumerate([(8, 63), (0, 0), (0, pc), (1, count), (vi, count)], 20):
                records.append([tag, step, 12, a, b])
            if step == 1:
                records.extend([25, step, 12, i, 0] for i in range(64))
            if step == 20000000:
                records.extend([25, step, 12, i, v * 257] for i, v in enumerate([1, 4, 1, 16]))
                records.append([27, step, 12, 1, 0x10000000])
        return np.array(records, dtype=">u4")

    def test_poll_index(self):
        from timeline import controller
        data = self.capture()
        response = controller("control", data, snapshots(data), bytes.fromhex("0000000010000000"))
        self.assertEqual(response["starts"], 1)
        with self.assertRaises(ValueError):
            controller("control", data[data[:, 0] != 27], snapshots(data), bytes.fromhex("1000000010000000"))

    def test_changed_tail_and_checkpoint(self):
        from timeline import analyze
        lines = sample()
        lines[10] = "STATE 20000000 80000404 1 0 0 0 1 00000000"
        lines[9] = "TAIL 20000000 80000404"
        lines[-4] = "STATE 1000000000 80000500 110 1 1 4 1 00000000"
        lines[-3] = "COUNTS 2 1 1 false"
        with tempfile.TemporaryDirectory() as tmp:
            raw, pad = Path(tmp) / "trace", Path(tmp) / "pad"
            self.capture().tofile(raw)
            pad.write_bytes(bytes.fromhex("1000000010000000"))
            with self.assertRaisesRegex(ValueError, "checkpoint PC"):
                analyze("control", raw, score("control", lines, 2), pad)
            lines[9] = "TAIL 20000000 80000400"
            lines[10] = lines[10].replace("80000404", "80000400")
            self.assertEqual(analyze("control", raw, score("control", lines, 2), pad)["first_poll"], 20000000)
