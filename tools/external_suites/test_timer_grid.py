"""Synthetic N64P telemetry for the single-case timer sweep."""
import struct
import unittest
import zlib

from timer_grid import evaluate


def record(observed=2, summary=0, case=542, marker=0x454E4421):
    words = [0x4E363450, 1, 96] + [0] * 9 + [1, case, 0, summary, 2, observed, 41, 48, 0, 0, marker]
    payload = struct.pack(">23I", *words)
    payload += struct.pack(">I", zlib.crc32(payload))
    lines = "".join(f"N64P {payload[i:i+32].hex()}\n" for i in range(0, 96, 32))
    return ("RATTLEN64_PIPELINE enabled\n"
            f"Timing: Failed {summary} of 1 tests\n" + lines +
            "NEMU64_DONE reason=emux_exit steps=53 final_pc=0x80001000\n")


class TimerGrid(unittest.TestCase):
    def test_measured_iterations(self):
        self.assertEqual(evaluate(record(), 8, 60)["status"], "pass")
        self.assertEqual(evaluate(record(observed=3), 8, 60)["status"], "fail")
        self.assertEqual(evaluate(record(summary=1), 8, 60)["status"], "fail")

    def test_inconsistent_telemetry(self):
        for line in (record(case=543), record() + record(), record().replace("454e4421", "454e4422"),
                     record().replace("00000029", "0000002a"), record().replace("53 ", "61 ")):
            with self.subTest(log=line), self.assertRaises(ValueError):
                evaluate(line, 8, 60)
        with self.assertRaises(ValueError):
            evaluate(record(), 5, 60)

    def test_invalid_identity_with_recomputed_crc(self):
        for log in (record(case=543), record(marker=0x454E4422)):
            with self.assertRaisesRegex(ValueError, "case or marker"):
                evaluate(log, 8, 60)
        with self.assertRaisesRegex(ValueError, "checksum"):
            evaluate(record().replace("00000029", "0000002a"), 8, 60)
        with self.assertRaises(ValueError):
            evaluate(record() + "N64P truncated\n", 8, 60)

    def test_budget_is_a_distinct_outcome(self):
        log = "RATTLEN64_PIPELINE enabled\nNEMU64_DONE reason=budget steps=42 final_pc=0x10\n"
        self.assertEqual(evaluate(log, 2, 42), dict(status="budget", steps=42))
        with self.assertRaises(ValueError):
            evaluate(log, 2, 43)
