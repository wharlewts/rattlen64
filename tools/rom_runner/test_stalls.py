"""Public status and receipt controls. The full panel stays private."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from tools.rom_runner.stalls import CLEAN, progress, score, verify


class Stalls(unittest.TestCase):
    def test_no_reclassification(self):
        row = dict(vi=101, sp_tasks_run=1, rdp_cmds=1, unique_fb_crcs=2, stall=0,
                   stall_detected=False, exc0=1_000_001, exc_counts={"0": 1_000_001},
                   confirmed=5, cic="CIC-6102", pc=0)
        observed = score(row, CLEAN)
        self.assertEqual(observed["status"], "IRQ Storm")
        self.assertEqual(observed["unconfirmed"], 999_996)
        self.assertTrue(observed["regression"] and observed["strict"])
        row.update(exc0=1_000_000, exc_counts={"0": 1_000_000}, unique_fb_crcs=1)
        observed = score(row, CLEAN)
        self.assertTrue(observed["clean"])
        self.assertFalse(observed["strict"])
        row.update(rdp_cmds=0, commands=2000)
        self.assertEqual(score(row, CLEAN)["status"], "Active w/ Late Stall")

    def test_progress_limits(self):
        first = dict(cycles=10**7, exc0=1_000_000, sp_tasks_run=4, ctrl_polls=1,
                     rdp_cmds=0, commands=12)
        second = dict(first, cycles=2*10**7, exc0=1_000_001, ctrl_polls=2)
        self.assertEqual(progress(dict(windows=[first, second])), {
            "legacy_threshold": [10**7, 2*10**7], "ctrl_polls": [10**7, 2*10**7],
            "commands": [0, 10**7], "sp_tasks_run": [0, 10**7]})

    def test_stale_receipts(self):
        report = dict(provenance=dict(crates="1"*64), rows={"control": {"clean": False}})
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            path = Path(tmp) / "subset.json"
            verify(path, report, write=True)
            original = path.read_bytes()
            for change in (dict(rows={}), dict(provenance=dict(crates="2"*64)),
                           dict(rows={"control": {"clean": True}})):
                path.write_text(json.dumps(report | change, sort_keys=True, separators=(",", ":")) + "\n")
                with self.assertRaises(ValueError):
                    verify(path, report)
            path.write_bytes(original)
            verify(path, report)

    def test_no_vi_prefix(self):
        from tools.rom_runner.c1 import FIELDS
        from tools.rom_runner.stalls import compare_prefix

        def run(steps, tasks):
            row = dict.fromkeys(FIELDS, 0)
            row.update(cycles=steps, sp_tasks_run=tasks)
            return dict(row, windows=[row], edges=[], mi_counts=[], ip_counts=[])

        short = run(20_000_000, 1)
        compare_prefix(short, run(10**9, 1))
        with self.assertRaises(ValueError):
            compare_prefix(short, run(10**9, 0))
        with self.assertRaises(ValueError):
            compare_prefix(short, run(20_000_000, 2))
        with self.assertRaises(ValueError):
            compare_prefix(short, run(10**9, 1) | {"first_dp": 1})

    def test_interval_across_checkpoint(self):
        from tools.rom_runner.c1 import FIELDS
        from tools.rom_runner.stalls import compare_prefix

        def trace(cycles, **updates):
            row = dict.fromkeys(FIELDS, 0)
            row.update(cycles=cycles, commands=2, rdp_cmds=1, first_dp=1, first_sync=2,
                       ctrl_polls=2, p1_reads=1, si_dmas=3, vi=1)
            row.update(updates)
            return dict(row, windows=[row], edges=[], mi_counts=[], ip_counts=[])

        short = trace(20_000_000)
        compare_prefix(short, trace(10**9, commands=3, rdp_cmds=2))
        for change in (dict(rdp_cmds=2), dict(p1_reads=2), dict(ctrl_polls=3)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare_prefix(short, trace(10**9, **change))

        supplied = trace(20_000_000, vi=10, samples=1, with_pad=1)
        extra = trace(10**9, vi=10, samples=3, with_pad=3, p1_reads=3, ctrl_polls=4, si_dmas=5)
        with self.assertRaisesRegex(ValueError, "too many sampled"):
            compare_prefix(supplied, extra, 64)
        with self.assertRaisesRegex(ValueError, "read past"):
            compare_prefix(supplied, trace(10**9, vi=12, samples=1, with_pad=2,
                                          p1_reads=2, ctrl_polls=3, si_dmas=4), 40)
