"""Host-only oracle, mutation and archive checks. No Rattle installation needed."""
import json
from pathlib import Path
import tempfile
import unittest

import instrument
import oracle


def slots(name, case):
    rows = oracle.predict_case(name, case, list(oracle.cases())[case - 1])
    return [dict(zip(oracle.SLOT.split(), row[1:], strict=True)) for row in rows if row[0] == "S"]


class SlotTraceTests(unittest.TestCase):
    def test_windows(self):
        for timing, first in (
            ("F", [4992] * 6),
            ("L", [4992, 4992, 19782, 4992, 4992, 12387]),
            ("M", [7950, 6471, 21261, 6840, 6378, 13773]),
        ):
            windows = [slots(f"event-{timing}S00", case) for case in range(1, 7)]
            self.assertEqual([line[1]["offset"] for line in windows], first)
            for line, count in zip(windows, [5] * 3 + [8] * 3, strict=True):
                self.assertEqual(len(line), 11)
                self.assertEqual([r["address"] for r in line if r["active"]],
                                 [0x2FFFC0 + i * 64 for i in range(count)])

    def test_two_lines_and_refresh(self):
        line = slots("event-LS11", 7)
        self.assertEqual(len(line), 22)
        self.assertEqual([(r["line_tick"], r["refresh_start"], r["refresh_end"], r["start"])
                          for r in line if r["index"] == 0],
                         [(0, 2961, 3447, 3447), (35750, 38709, 39195, 39195)])
        self.assertEqual([(r["bank"], r["row"], r["hit"]) for r in line[:3]],
                         [(2, 511, 0), (2, 511, 1), (3, 0, 0)])
        self.assertEqual(line[11]["address"] - line[0]["address"], 640)
        self.assertEqual(slots("legacy-LS11", 7)[0]["address"], line[11]["address"])
        self.assertEqual(slots("event-LS01", 14)[0]["bus_free"], 3447)
        self.assertEqual(slots("event-LS01", 13)[0]["bus_free"], 0)

    def test_phase(self):
        for case, key, legacy, event in ((8, "active", 1, 0), (9, "active", 0, 1),
                                         (10, "row", 7, 6), (11, "active", 0, 1)):
            self.assertEqual(slots("legacy-LS00", case)[1][key], legacy)
            self.assertEqual(slots("event-LS00", case)[1][key], event)
        self.assertEqual(slots("event-MS00", 12)[1]["end"], 6615)

    def test_mutations(self):
        name = "event-LS11"
        raw = oracle.predict(name)
        lines = raw.splitlines(keepends=True)
        for idx in (0, 11):  # slot and endpoint
            fields = lines[idx].split()
            for i in range(1, len(fields)):
                wrong = fields.copy()
                wrong[i] = str(int(wrong[i]) + 1).encode()
                bad = raw.replace(lines[idx], b" ".join(wrong) + b"\n", 1)
                with self.assertRaises(ValueError):
                    oracle.check(name, bad)
        for bad in (raw[:-1], raw + b"\n", lines[0] + raw, oracle.predict("legacy-LS11"),
                    lines[1] + lines[0] + b"".join(lines[2:])):
            with self.assertRaises(ValueError):
                oracle.check(name, bad)

    def test_published(self):
        oracle.verify(Path(__file__).with_name("summary.json"))

    def test_report(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name in oracle.NAMES:
                (folder / f"{name}.log").write_bytes(oracle.predict(name))
            result = oracle.report(folder)
            self.assertEqual(result["slot_records"], 5312)
            out = folder / "summary.json"
            out.write_text(json.dumps(result))
            oracle.verify(out)
            for field, value in (("trace_mismatches", False), ("silicon_unresolved_cases", 0),
                                 ("traces", result["traces"][1:]), ("sample", [])):
                out.write_text(json.dumps({**result, field: value}))
                with self.assertRaises(ValueError):
                    oracle.verify(out)
            (folder / "event-MS11.log").unlink()
            with self.assertRaises(ValueError):
                oracle.report(folder)

    def test_scratch_guard(self):
        with tempfile.TemporaryDirectory() as temp:
            tree = Path(temp)
            pipe = tree / instrument.PIPE
            pipe.parent.mkdir(parents=True)
            pipe.write_text("untouched")
            (tree / ".git").mkdir()
            with self.assertRaisesRegex(ValueError, "separate"):
                instrument.install(tree)
            self.assertEqual(pipe.read_text(), "untouched")


if __name__ == "__main__":
    unittest.main()
