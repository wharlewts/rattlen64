"""End-to-end offline tests with two generated inputs and a synthetic log emitter."""
from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import commercial_sweep as sweep
from tools.commercial_sweep.__main__ import main

EMITTER = """#!/usr/bin/env python3
from pathlib import Path
import sys
_, mode, rom, pad, steps, tv, save = sys.argv
assert mode == "--c1"
size = Path(pad).stat().st_size
with Path(rom + ".visits").open("a") as stream:
    print(steps, file=stream)
print("C1", steps, tv, save, size, 63)
def window(tag, cycles, vi, crc):
    consumed = int(bool(size))
    print(tag, cycles, vi, 0, 1, 2, consumed, 3, 4, 12, 6, consumed, consumed,
          0, 0, 0, 0, 0, 12, 15 * consumed, crc, 0, consumed)
window("TICK", 18000000, 60, 8)
if int(steps) > 20000000:
    window("TICK", 36000000, 120, 8)
for bit in range(6):
    print("MI", bit, 0, 0, 0)
for bit in range(8):
    print("IP", bit, 0)
window("END", steps, 120 if int(steps) > 20000000 else 60, 8 if size else 9)
"""


class Sweep(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = root = Path(temp.name)
        self.out = root / "out"
        self.runner = root / "runner"
        self.runner.write_text(EMITTER)
        self.runner.chmod(0o700)
        self.records = {}
        for slug, pad_bytes in [("stream", b"data"), ("neutral", b"")]:
            rom, pad = root / slug, root / (slug + ".pad")
            rom.write_text(slug)
            pad.write_bytes(pad_bytes)
            self.records[slug] = dict(
                source="tas" if pad_bytes else "swarm_attract", cic_seed=63, cic="CIC-6102",
                controller_mask=1, rom=rom, pad=pad, rom_sha256=sweep.digest(rom),
                pad_sha256=sweep.digest(pad), pad_size=len(pad_bytes),
                tv=int(bool(pad_bytes)), eeprom=4 if pad_bytes else 16,
                historical_status=sweep.inputs.CLEAN, wave4=None, wave5=None,
                original=dict(status=sweep.inputs.CLEAN, vi=180, sp_tasks_run=2, rdp_cmds=1))
        self.digests = dict(source_sha256="a" * 64)
        inventory = patch.multiple(sweep.inputs, STREAMS={"tas": 1, "swarm_attract": 1},
                                   validate_inputs=lambda *a, **kw: self.records)
        provenance = patch.object(sweep, "provenance", side_effect=lambda a:
                                  dict(self.digests, runner_sha256=sweep.digest(a.runner)))
        for mock in (inventory, provenance):
            mock.start()
            self.addCleanup(mock.stop)
        self.control = self.out / str(sweep.CONTROL)
        self.full = self.out / str(sweep.FULL)

    def invoke(self, phase, success=True, flags=()):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = main([phase, "--fleet", str(self.root), "--roms", str(self.root),
                       "--out", str(self.out), "--runner", str(self.runner), *flags])
        self.assertNotIn(str(self.root), stdout.getvalue() + stderr.getvalue())
        self.assertEqual(rc, 0 if success else 1, stderr.getvalue())
        if not success:
            failure = json.loads(stderr.getvalue())
            self.assertIn("subset", failure["status"])
            self.assertEqual(failure["expected"], {"tas": 1, "swarm_attract": 1})
        return stdout.getvalue()

    def complete(self):
        for phase in ("plan", "controls", "run", "verify"):
            self.invoke(phase, flags=["--jobs", "2"])

    def test_two_horizons(self):
        self.invoke("plan")
        self.invoke("run", False)
        self.assertFalse(list(self.root.glob("*.visits")))
        self.complete()
        for path in self.out.rglob("*.json"):
            self.assertNotIn(str(self.root), path.read_text())
        report = json.loads((self.out / "report.json").read_text())
        self.assertEqual(report["newly_nonclean"], ["neutral"])
        self.assertEqual(report["groups"]["all"], dict(
            expected=2, active=2, clean=1, strict_gameplay=0, changing=1,
            polled=2, p1_read=1, consumed=1, newly_nonclean=1, newly_inactive=0))
        self.assertEqual(report["groups"]["swarm_attract"]["consumed"], 0)
        self.assertEqual(report["groups"]["tas"]["consumed"], 1)
        self.assertEqual((self.root / "stream.visits").read_text(), "20000000\n1000000000\n")

    def test_resume(self):
        self.invoke("plan")
        self.invoke("controls")
        case = self.control / "stream"
        case.rename(self.out / "attempts" / "incomplete")
        self.invoke("run", False)
        self.invoke("controls")
        self.invoke("run")
        self.invoke("run")
        self.invoke("verify")
        self.assertEqual((self.root / "stream.visits").read_text(), "20000000\n20000000\n1000000000\n")
        self.assertEqual((self.root / "neutral.visits").read_text(), "20000000\n1000000000\n")

    def test_reject_tamper(self):
        self.complete()
        for path in [self.out / "plan.json", self.out / "report.json", self.runner,
                     self.control / "neutral/stdout", self.full / "stream/receipt.json",
                     self.full / "neutral/stderr", self.full / "stream/stdout"]:
            with self.subTest(name=path.name):
                before = path.read_bytes()
                path.write_bytes(before + b"!")
                self.invoke("verify", False)
                path.unlink()
                self.invoke("verify", False)
                path.write_bytes(before)
        (self.full / "extra").mkdir()
        self.invoke("verify", False)
        (self.full / "extra").rmdir()
        self.digests["source_sha256"] = "b" * 64
        self.invoke("verify", False)
        self.invoke("run", False)
        self.invoke("plan", False)

    def test_input_drift_and_failures(self):
        self.invoke("plan")
        with patch.object(sweep.inputs, "validate_inputs", side_effect=FileNotFoundError(str(self.root))):
            self.invoke("controls", False)
        self.records["stream"]["pad"].write_bytes(b"edit")
        self.invoke("controls", False)
        self.assertFalse((self.root / "stream.visits").exists())
        self.records["stream"]["pad"].write_bytes(b"data")
        with patch.object(sweep.subprocess, "run", side_effect=sweep.subprocess.TimeoutExpired(
                cmd=str(self.runner), timeout=10)):
            self.invoke("controls", False)
        self.invoke("run", False)

    def test_diverging_prefix(self):
        self.runner.write_text(EMITTER.replace("60, 8)", "60, int(steps))"))
        self.invoke("plan")
        self.invoke("controls")
        self.invoke("run", False)
        self.assertFalse((self.out / "report.json").exists())

    def test_independent_predicates(self):
        data = dict(vi=101, sp_tasks_run=1, rdp_cmds=2, stall_detected=True,
                    exc_counts={"0": 1_000_001}, exc0=1_000_001, unique_fb_crcs=2,
                    pc=0, ctrl_polls=0, p1_reads=0, with_pad=0, samples=0)
        case = sweep.identity(self.records["stream"])
        row = sweep.outcomes(data, case)
        self.assertTrue(row["strict_gameplay"])
        self.assertFalse(row["clean"] or row["polled"] or row["consumed"])
        data.update(vi=100, sp_tasks_run=1, stall_detected=False, exc0=1_000_000,
                    exc_counts={"0": 1_000_000})
        self.assertTrue(sweep.outcomes(data, case)["newly_inactive"])
        data.update(vi=101)
        self.assertTrue(sweep.outcomes(data, case)["clean"])

    def test_horizon_tamper(self):
        self.complete()
        short, long = (json.loads((root / "stream/receipt.json").read_text())["telemetry"]
                       for root in (self.control, self.full))
        for changed in [dict(cycles=0), dict(cycles=sweep.FULL - 1),
                        dict(cycles=sweep.FULL + 1, vi=10_000),
                        dict(cycles=sweep.CONTROL - 1, vi=10_000),
                        dict(vi=10_001), dict(vi=10)]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                sweep.compare_prefix(short, long | changed)
        with self.assertRaisesRegex(ValueError, "missing later window"):
            sweep.compare_prefix(short, long | dict(windows=long["windows"][:1]))
        original = sweep.c1.parse

        def missing_window(log, steps, *args):
            data = original(log, steps, *args)
            if steps == sweep.FULL:
                data["windows"] = []
            return data

        with patch.object(sweep.c1, "parse", side_effect=missing_window):
            self.invoke("verify", False)
        with self.assertRaisesRegex(ValueError, "early endpoint"):
            sweep.compare_prefix(short | dict(vi=10_000), long | dict(vi=10_000))

    def test_p1_consumption(self):
        self.complete()
        row = json.loads((self.full / "stream/receipt.json").read_text())
        data, case = row["telemetry"], row["identity"]
        armed = data | dict(p1_reads=0, samples=0, with_pad=0)
        self.assertTrue(sweep.outcomes(armed, case)["polled"])
        self.assertFalse(sweep.outcomes(armed, case)["consumed"])
        self.assertFalse(sweep.outcomes(armed | dict(p1_reads=1), case)["consumed"])
        for changed in [dict(p1_reads=0), dict(ctrl_polls=0), dict(with_pad=0),
                        dict(samples=0), dict(samples=2, with_pad=2, p1_reads=2)]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                sweep.outcomes(data | changed, case)
        log = self.full / "stream/stdout"
        lines = log.read_text().splitlines()
        lines[-1] = lines[-1].rsplit(" ", 1)[0] + " 0"
        log.write_text("\n".join(lines) + "\n")
        self.invoke("verify", False)

    def test_checkpoint_deltas(self):
        # Both traces separately pass. Each control increment since VI 60
        # must constrain the remaining interval before the VI 120 tick.
        self.complete()

        def parse(root, budget, changes):
            path = root / "stream/stdout"
            records = []
            for line in path.read_text().splitlines():
                tag, *fields = line.split()
                if tag in ("TICK", "END"):
                    updates = dict(p1_reads=2)
                    if int(fields[0]) > sweep.CONTROL:
                        updates.update(changes)
                    if int(fields[0]) < sweep.CONTROL:
                        updates = dict(commands=2, ctrl_polls=4, si_dmas=9,
                                       p1_reads=1, with_pad=1, samples=1)
                    for key, value in updates.items():
                        fields[sweep.c1.FIELDS.index(key)] = str(value)
                records.append(" ".join([tag, *fields]))
            copy = self.root / "copy"
            copy.write_text("\n".join(records) + "\n")
            return sweep.c1.parse(copy, budget, 1, 4, 4)

        short = parse(self.control, sweep.CONTROL, {})
        sweep.compare_prefix(short, parse(self.full, sweep.FULL, {}), 4)
        for change in (dict(rdp_cmds=2), dict(p1_reads=3), dict(ctrl_polls=7)):
            long = parse(self.full, sweep.FULL, change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                sweep.compare_prefix(short, long, 4)


class SourceScope(unittest.TestCase):
    def test_dependencies(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for scope in sweep.SCOPES:
                path = root / scope
                if path.suffix:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b"source")
                else:
                    path.mkdir(parents=True, exist_ok=True)
            runner = root / "runner"
            runner.write_bytes(b"binary")
            command = root / "tools/rom_runner/src/c1.rt"
            command.write_bytes(b"source")
            with patch.object(sweep, "ROOT", root), patch.object(sweep, "tree_digest"), \
                    patch.object(sweep.subprocess, "check_output", return_value=b"revision"):
                args = Namespace(runner=runner, build_log=None)
                baseline = sweep.provenance(args)["source_sha256"]
                (root / "tools/rom_runner/stalls.py").write_bytes(b"unrelated")
                self.assertEqual(sweep.provenance(args)["source_sha256"], baseline)
                for name in ("tools/rom_runner/c1.py", "tools/rom_runner/checkpoint.py",
                             "tools/commercial_inputs/__init__.py",
                             "tools/verify_cleanroom/replay_core.py", "tools/rom_runner/src/c1.rt"):
                    path = root / name
                    path.write_bytes(b"changed")
                    self.assertNotEqual(sweep.provenance(args)["source_sha256"], baseline)
                    path.write_bytes(b"source")
