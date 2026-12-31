"""Exercise all three commands with a synthetic executable and dummy inputs."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.capacity_review import corroborate as panel
from tools.capacity_review.test_capacity_review import START, synthetic
from tools.commercial_sweep import digest, encoded

EMITTER = r"""
import os, sys
from pathlib import Path
_, mode, rom, pad, steps, tv, cap = sys.argv
assert len(os.sched_getaffinity(0)) <= 2
assert mode == "--c1" and tv == "1" and cap in ("4", "16")
assert Path(rom).read_bytes() and not Path(pad).read_bytes()
print("C1", steps, tv, cap, 0, 63)
for bit in range(6):
    print("MI", bit, 0, 0, 0)
for bit in range(8):
    print("IP", bit, 0)
print("END", steps, 2, *([0] * 20))
"""


class Corroborate(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.runner = base / "runner"
        self.runner.write_text(f"#!{sys.executable}\n" + EMITTER)
        self.runner.chmod(0o700)
        self.out = base / "fresh"
        self.runs = base / "first"
        self.runs.mkdir()
        pad = base / "pad"
        pad.write_bytes(b"")
        self.records, self.rows, cases = {}, {}, {}
        for i in range(13):
            slug = f"item{i}"
            rom = base / slug
            rom.write_text(slug)
            self.records[slug] = dict(rom=rom, pad=pad, pad_size=0, cic_seed=63)
            cases[slug] = dict(rom=digest(rom), pad=digest(pad), tv=1)
            for budget in (panel.CONTROL, panel.FULL):
                for cap in (4, 16):
                    key = f"{slug}.{cap}.{budget}"
                    log = self.runs / (key + ".stdout")
                    log.write_bytes(synthetic(budget, cap))
                    (self.runs / (key + ".stderr")).write_bytes(b"")
                    self.rows[key] = dict(end=START, stdout=digest(log))
        plan = dict(runner=digest(self.runner), timeout=120, cases=cases, vi_limit=10000)
        self.original = dict(runs=self.rows, plan=plan, records_sha256="a" * 64,
                             provenance=dict(primary={}), verified=52)
        mocks = patch.multiple(panel.first, load_records=lambda _: self.records,
                               review=lambda *args: self.original)
        mocks.start()
        self.addCleanup(mocks.stop)
        self.options = ["--runs", str(self.runs), "--emulators", str(base / "catalogs"),
                        "--identities", "identities", "--runner", str(self.runner),
                        "--build-log", "log", "--primary", "primary", "--repeat", "repeat",
                        "--out", str(self.out), "--expect-records", "a" * 64]

    def invoke(self, *args, failure=None):
        out, err = io.StringIO(), io.StringIO()
        affinity = os.sched_getaffinity(0)
        with redirect_stdout(out), redirect_stderr(err):
            if failure is None:
                panel.main(self.options + list(args))
            else:
                with self.assertRaises(SystemExit) as error:
                    panel.main(self.options + list(args))
                self.assertEqual(error.exception.code, 2)
                self.assertIn(failure, err.getvalue())
        self.assertEqual(os.sched_getaffinity(0), affinity)
        if failure is None:
            return json.loads(out.getvalue())

    def declare(self):
        return self.invoke("declare")["declaration_sha256"]

    def test_replay_and_read_only_verification(self):
        pin = self.declare()
        self.assertEqual(pin, digest(self.out / "declaration.json"))
        self.invoke("declare", failure="new output")
        self.invoke("launch", "--declaration", "0" * 64, failure="identity mismatch")
        result = self.invoke("launch", "--declaration", pin)
        self.assertEqual(result["matched"], 52)
        self.invoke("launch", "--declaration", pin, failure="unexpected or missing")
        verify = ["verify", "--declaration", pin, "--receipt", result["receipt_sha256"]]
        with patch.object(panel.subprocess, "run", side_effect=AssertionError("launched")):
            self.assertEqual(self.invoke(*verify)["matched"], 52)
            self.invoke(*verify[:-1], "0" * 64, failure="identity mismatch")
        key = "item0.16.1000000000"
        receipt = self.out / "1000000000" / key / "execution.json"
        meta = json.loads(receipt.read_bytes())
        self.assertEqual(meta["argv"][-3:], ["1000000000", "1", "16"])
        self.assertEqual(meta["before"], meta["after"])
        receipt.chmod(0o600)
        for change in (dict(exit=False), dict(argv=meta["argv"][:-1] + ["4"]),
                       dict(before={}), dict(after={}), dict(declaration="0" * 64)):
            receipt.write_bytes(encoded(meta | change))
            self.invoke(*verify, failure="execution mismatch")
        receipt.write_bytes(encoded(meta | dict(start=START)))
        self.invoke(*verify, failure="invalid execution interval")
        receipt.write_bytes(encoded(meta))
        gate = self.out / "controls.json"
        original = gate.read_bytes()
        gate.chmod(0o600)
        gate.write_bytes(encoded(json.loads(original) | dict(utc=START)))
        self.invoke(*verify, failure="invalid controls.json")
        gate.write_bytes(original)
        (self.runs / (key + ".stdout")).write_bytes(b"stale")
        self.invoke(*verify, failure="identity mismatch")

    def test_inconsistent_control_blocks_long_phase(self):
        self.rows["item0.4.20000000"]["stdout"] = "0" * 64
        self.invoke("launch", "--declaration", self.declare(), failure="failed or differed")
        self.assertFalse((self.out / "controls.json").exists())
        self.assertFalse((self.out / "1000000000").exists())

    def test_post_declaration_input_drift(self):
        pin = self.declare()
        self.records["item0"]["rom"].write_bytes(b"changed")
        self.invoke("launch", "--declaration", pin, failure="input drift")
        self.assertFalse((self.out / "1000000000").exists())

    def test_control_revalidated_before_long_call(self):
        pin = self.declare()
        execute = panel.execute

        def alter(folder, *args):
            execute(folder, *args)
            if folder.name == "item0.4.20000000":
                (folder / "stdout").write_bytes(b"corrupt")

        with patch.object(panel, "execute", side_effect=alter):
            self.invoke("launch", "--declaration", pin, failure="identity mismatch")
        self.assertFalse((self.out / "1000000000").exists())

    def test_no_output_inside_reference(self):
        self.options[self.options.index("--out") + 1] = str(self.runs / "child")
        self.invoke("declare", failure="inside reference")
        self.assertFalse((self.runs / "child").exists())

    def test_failed_exit_with_matching_stdout(self):
        self.runner.write_text(self.runner.read_text() + "\nsys.exit(1)\n")
        self.original["plan"]["runner"] = digest(self.runner)
        self.invoke("launch", "--declaration", self.declare(), failure="failed or differed")
        paths = list(self.out.glob("20000000/*/execution.json"))
        self.assertTrue(paths)
        self.assertEqual({json.loads(p.read_bytes())["exit"] for p in paths}, {1})
        self.assertFalse((self.out / "1000000000").exists())

    def test_timeout_records_failure(self):
        pin = self.declare()
        error = panel.subprocess.TimeoutExpired(["dummy"], 120)
        with patch.object(panel.subprocess, "run", side_effect=error):
            self.invoke("launch", "--declaration", pin, failure="failed or differed")
        paths = list(self.out.glob("20000000/*/execution.json"))
        self.assertTrue(paths)
        self.assertEqual({json.loads(p.read_bytes())["exit"] for p in paths}, {"timeout"})
        self.assertFalse((self.out / "1000000000").exists())

    def test_post_launch_input_drift(self):
        pin = self.declare()
        run = panel.subprocess.run

        def change(argv, **kwargs):
            result = run(argv, **kwargs)
            Path(argv[2]).write_text("different")
            return result

        with patch.object(panel.subprocess, "run", side_effect=change):
            self.invoke("launch", "--declaration", pin, failure="input drift")
        self.assertFalse((self.out / "1000000000").exists())

    def test_checkout_denied_on_declare_and_launch(self):
        checkout = self.out.parent / "checkout"
        checkout.mkdir()
        alias = self.out.parent / "alias"
        alias.symlink_to(checkout, target_is_directory=True)
        index = self.options.index("--out") + 1
        with patch.object(panel.first.sweep, "ROOT", checkout):
            self.options[index] = str(alias / "fresh")
            self.invoke("declare", failure="outside repo")
            self.assertFalse((checkout / "fresh").exists())
            self.options[index] = str(self.out)
            pin = self.declare()
            self.out.rename(checkout / "fresh")
            self.options[index] = str(alias / "fresh")
            with patch.object(panel, "execute", side_effect=AssertionError("launched")):
                self.invoke("launch", "--declaration", pin, failure="outside repo")

    def test_moved_panel_under_primary_attempts(self):
        primary = self.out.parent / "primary"
        destination = primary / "attempts" / "panel"
        destination.parent.mkdir(parents=True)
        self.options[self.options.index("--primary") + 1] = str(primary)
        pin = self.declare()
        self.out.rename(destination)
        self.options[self.options.index("--out") + 1] = str(destination)
        with patch.object(panel, "execute", side_effect=AssertionError("launched")):
            self.invoke("launch", "--declaration", pin, failure="inside reference")
        self.assertEqual(list(destination.iterdir()), [destination / "declaration.json"])
