import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.late_progress.report import check, compare, split, vector
from tools.late_progress.run import pulse
from tools.late_progress.stage import stage


class LateTest(unittest.TestCase):
    def test_vector(self):
        self.assertTrue(vector([2, 3, 1, 0xffffffff80000000, 1, 0, 1]))
        self.assertTrue(vector([2, 15, 1, 0xffffffff80000180, 1, 0, 1]))
        self.assertTrue(vector([2, 2, 1, 0xffffffffbfc00280, 1, 0, 0x400000]))
        self.assertFalse(vector([2, 15, 1, 0xffffffff80000000, 1, 0, 1]))
        self.assertFalse(vector([2, 10, 1, 5, 1, 0, 1]))

    def test_projection(self):
        sample = (b"C1\nLAST 10 1 0 0 0 0 0 0 0\nCPU 1 2 3 4 5 5 6 7 1 0 0\n"
                  b"DEV 1 1 0 0 0 0 8 63 0 0 0 0 0\nEND\n")
        ordinary, rows, events = split(sample)
        self.assertEqual(ordinary, b"C1\nEND\n")
        self.assertEqual(rows[0]["longest"], 5)
        self.assertEqual(events["PACKET"], [])
        for bad in (sample.replace(b"LAST", b"GONE"), sample.replace(b"LAST 10", b"LAST +10"),
                    sample.split(b"DEV")[0]):
            with self.assertRaises(ValueError):
                split(bad)

    def test_repeat(self):
        rows = [dict(vi=i, cycles=i, pc=8, origin=6, loops=0, longest=0,
                     sp=0, dp=0, sync=0, si=0, pi=0, p1=0, start=0, tasks=0, commands=0,
                     syncs=0, replies=0, intr=0, rises=0, clears=0, accepted=0) for i in range(1, 302)]
        end = dict(vi=301, cycles=301, stall=301, windows=[],
                   mi_counts=[dict(rises=0, falls=0, entries=0)]*4)
        self.assertEqual(check(rows, end), 301)
        rows[1]["origin"] = 7
        with self.assertRaisesRegex(ValueError, "endpoint"):
            check(rows, end)
        rows[1]["origin"] = 6
        rows[1]["sp"] = 3
        with self.assertRaisesRegex(ValueError, "last event"):
            check(rows, end)

    def test_prefix(self):
        short = ([1, 2, 3], dict(TRAP=[], PACKET=[], DMA=[]))
        full = ([1, 2, 4], dict(TRAP=[], PACKET=[], DMA=[[20000001]]))
        compare(short, full, 2)
        with self.assertRaises(ValueError):
            compare(short, full, 3)
        full[1]["DMA"] = [[20000000]]
        with self.assertRaises(ValueError):
            compare(short, full, 2)

    def test_pulse(self):
        words = pulse(335)
        for i, expected in [(334, 0), (335, 16), (364, 16), (365, 0), (395, 16)]:
            self.assertEqual(words[4*i:4*i+4], bytes([expected, 0, 0, 0]))

    def test_stage_guards(self):
        with self.assertRaises(ValueError):
            stage(Path(__file__).parent)
        with TemporaryDirectory() as tmp, self.assertRaises(FileExistsError):
            stage(Path(tmp))

    def test_control_changes(self):
        from tools.late_progress.report import check_last
        row = dict(cycles=100, sp=1, dp=5, sync=5, tasks=1, commands=2, syncs=1, replies=0,
                   p1=0, pi=0, si=0, start=0, intr=8, rises=2, clears=1, accepted=1)
        check_last(row, {}, 0)
        for key, value in (("tasks", 0), ("dp", 0), ("commands", 0), ("sync", 6),
                           ("start", 1), ("intr", 0), ("clears", 2)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_last(dict(row, **{key: value}), {}, 0)

    def test_focus_prefix(self):
        from tools.late_progress.supplement import check_focus
        original = (b"LAST 10 1 0 0 0 0 0 0 0\nCPU 1 2 3 4 5 5 6 7 1 0 0\n"
                    b"DEV 1 1 0 0 0 0 8 63 0 0 0 0 0\n")
        focused = b"WATCH 1 2 3 4 5 6\n" + original
        check_focus(focused, original, 10)
        for bad in (focused.replace(b"CPU 1", b"CPU 2"), b"DMA 1 1 0\n" + focused):
            with self.assertRaises(ValueError):
                check_focus(bad, original, 10)
