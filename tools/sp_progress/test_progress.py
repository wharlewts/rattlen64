"""Synthetic event checks only. No commercial inputs required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.sp_progress.defer import prepare
from tools.sp_progress.phase import prepare as phase
from tools.sp_progress.extend import common, counters
from tools.sp_progress.run import closure, compare, validators
from tools.sp_progress.sensitivity import timeline
from tools.sp_progress.stage import ROOT, stage
from tools.sp_progress.summary import Summary


def launch(summary, kind=2, cycle=1):
    summary.event(cycle, 4, 4, 0, 8, 63, 0xFC0, 16)
    summary.event(cycle, 4, 4, 0, 8, 127, 0x1000, 256)
    words = [kind, 0, 256, 128, 512, 64, 640, 32, 0, 0, 0, 0, 768, 16, 0, 0]
    for index, word in enumerate(words):
        summary.event(cycle, 4, 9, 0, index, word, 0, 0)
    summary.read_totals = [0, 0]


class Instrumentation(unittest.TestCase):
    def test_disposable(self):
        with self.assertRaises(ValueError):
            stage(ROOT)
        with TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            stage(a)
            prepare(b)
            c = Path(tmp) / "c"
            phase(c)
            self.assertEqual(len({closure(a), closure(b), closure(c)}), 3)
            self.assertNotIn("delayed_si", (a / "crates/n64/src/lib.rt").read_text())
            with self.assertRaises(FileExistsError):
                stage(a)

    def test_si_boundary_and_drain(self):
        rows = [dict(vi=60, cycles=100, si_dmas=1), dict(vi=120, cycles=200, si_dmas=2),
                dict(vi=180, cycles=300, si_dmas=4)]
        issues = [[100, 0, 1, 0, 0], [200, 0, 3, 0, 1], [300, 1, 3, 0, 0]]
        counters(rows, issues, "early")
        for mode in ("late", "full"):
            with self.assertRaises(ValueError):
                counters(rows, issues, mode)
        issues[1][-1] = 0
        with self.assertRaises(ValueError):
            counters(rows, issues, "early")
        with self.assertRaises(ValueError):
            counters(rows, issues[:-1], "early")

    def test_impossible_pending(self):
        # A balanced completion count alone cannot justify an outstanding request.
        with self.assertRaisesRegex(ValueError, "outstanding"):
            counters([dict(vi=60, cycles=100, si_dmas=0)], [[100, 1, 0, 0, 1]], "late")
        first = dict(vi=120, cycles=100, si_dmas=0)
        for end, direct in [(200, 1), (2_010_100, 0)]:
            with self.assertRaisesRegex(ValueError, "outstanding"):
                counters([first, dict(vi=180, cycles=end, si_dmas=direct)],
                         [[100, 0, 1, 0, 1], [end, direct, 1, 0, 1]], "early")
        counters([first, dict(vi=120, cycles=101, si_dmas=0)],
                 [[100, 0, 1, 0, 1], [101, 0, 1, 0, 1]], "early")

    def test_validator_sources(self):
        expected = validators()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in expected:
                file = root / "tools" / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b"fixture")
            original = validators(root)
            for name in ("rom_runner/c1.py", "rom_runner/checkpoint.py", "rom_runner/stalls.py",
                         "commercial_inputs/__init__.py"):
                (root / "tools" / name).write_bytes(b"changed")
                self.assertNotEqual(original[name], validators(root)[name])

    def test_cpu_dma_invalidates_only_written_blocks(self):
        s = Summary()
        launch(s)
        s.transfer(3, 39, 0, 64)
        s.event(2, 0, 4, 0, 12, 0x80100F, 0, 67)  # two 16-byte rows with 8 skipped
        self.assertEqual(s.output, {80: 1})
        s.audio(0, 64)
        s.audio(4, 40)
        self.assertFalse(s.linked)
        s.audio(0, 80)
        s.audio(4, 8)
        self.assertEqual(s.linked, {1})
        s.transfer(3, 15, 0, 0)
        s.event(3, 0, 4, 0, 12, 0x1007, 0, 0xFFFFF8)
        self.assertNotIn(0, s.output)
        self.assertIn(8, s.output)

    def test_ai_length_reuses_address_until_replaced(self):
        s = Summary()
        launch(s)
        s.transfer(3, 7, 0, 0)
        s.audio(4, 8)
        s.audio(0, 65)
        s.transfer(3, 7, 0, 64)
        s.audio(4, 0)
        s.audio(4, 8)
        s.audio(4, 8)
        s.audio(0, 80)
        s.audio(4, 8)
        self.assertEqual(s.count["ai_pairs"], 5)
        self.assertEqual(s.count["ai_nonempty"], 4)
        self.assertEqual(s.count["ai_ranges"], 3)

    def test_prefix(self):
        first = dict(windows=[{"cycles": 2}, {"cycles": 3}], edges=[])
        other = dict(windows=[{"cycles": 2}, {"cycles": 9}], edges=[{"cycle": 4}])
        common(first, other, 2)
        with self.assertRaises(ValueError):
            common(first, other, 4)
        other["windows"][0]["commands"] = 1
        with self.assertRaises(ValueError):
            common(first, other, 2)

    def test_preserve_ordinary_output(self):
        with TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            a.write_bytes(b"C1\nSP 1 0 7 0 3 7 0 32\nTICK 2\nEND\n")
            b.write_bytes(b"C1\nTICK 2\nEND\n")
            compare(a, b)
            self.assertNotEqual(timeline(a, 2), timeline(b, 2))
            a.write_bytes(b"C1\nSP 1 0 11 0 3 7 0 32\nTICK 2\nEND\n")
            self.assertEqual(timeline(a, 2), timeline(b, 2))
            b.write_bytes(b"C1\nTICK 3\nEND\n")
            with self.assertRaises(ValueError):
                compare(a, b)

    def test_truncated_descriptor(self):
        s = Summary()
        s.event(1, 4, 9, 0, 0, 2, 0, 0)
        with self.assertRaises(ValueError):
            s.event(1, 4, 9, 0, 2, 0, 0, 0)
        with self.assertRaises(ValueError):
            s.finish(0, 1)

    def test_source_and_actor(self):
        s = Summary()
        launch(s)
        for mem, dram in ((0x1080, 512), (0, 640), (64, 768)):
            s.event(2, 4, 7, 8, 2, 15, mem, dram)
        s.event(3, 4, 1, 0, 12, 0, 0, 0)
        s.event(4, 4, 2, 0, 4, 0, 0, 0)
        s.event(5, 4, 6, 8, 9, 0, 0, 0)
        with self.assertRaises(ValueError):
            s.finish(1, 6)
        s.read_totals = [1, 0]
        result = s.finish(1, 6)
        for name in ("descriptor_dma", "boot_dma", "code_dma", "input_dma", "data_dma",
                     "cpu_dp_4", "rsp_dp_4"):
            self.assertEqual(1, result["events"][name])

    def test_audio_requires_full_single_task_range(self):
        s = Summary()
        launch(s)
        s.transfer(3, 0x801007, 0, 64)  # Two rows, each 8 bytes with 8 skipped.
        s.audio(0, 64)
        s.audio(4, 24)
        self.assertFalse(s.linked)
        s.transfer(3, 7, 0, 72)
        s.audio(0, 64)
        s.audio(4, 24)
        self.assertEqual(s.linked, {1})
        launch(s, cycle=2)
        s.transfer(3, 7, 0, 64)
        s.audio(0, 64)
        s.audio(4, 24)
        self.assertEqual(s.count["ai_ranges"], 1)
        self.assertEqual(s.grouped, {1, 2})
        launch(s, kind=1, cycle=3)
        s.transfer(3, 23, 0, 64)
        s.audio(0, 64)
        s.audio(4, 24)
        self.assertEqual(s.count["ai_ranges"], 1)


if __name__ == "__main__":
    unittest.main()
