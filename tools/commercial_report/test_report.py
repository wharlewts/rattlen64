"""Synthetic archived runs. No emulation or commercial inputs."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import commercial_sweep as sweep
from tools.commercial_report.__main__ import main, verified


def log(steps, stream, crc, draw=False, inactive=False):
    size = 4 if stream else 0
    lines = [f"C1 {steps} 1 4 {size} 63"]

    def window(tag, cycles, vi, frame):
        reads = int(stream)
        syncs = int(stream or draw)
        lines.append(f"{tag} {cycles} {vi} 0 1 {0 if inactive else 2} {syncs} 3 4 12 6 {reads} {reads} "
                     f"0 0 0 0 0 12 {15 * syncs} {frame} 0 {reads}")

    window("TICK", 18000000, 60, crc)
    full = steps == sweep.FULL
    if full:
        window("TICK", 36000000, 120, crc + int(draw))
    lines.extend(f"MI {bit} 0 0 0" for bit in range(6))
    lines.extend(f"IP {bit} 0" for bit in range(8))
    window("END", steps, 120 if full else 60, crc + int(draw and full))
    return "\n".join(lines) + "\n"


def fixture(out, build, crc=8, draw=False, duplicate=False, core="b", changes=False):
    out.mkdir()
    provenance = dict(revision="a" * 40, python="3.12.3", crates_sha256=core * 64,
                      classifier_sha256=sweep.inputs.CLASSIFIER, identities_sha256=sweep.inputs.IDENTITIES,
                      manifest_sha256=sweep.inputs.MANIFEST, wave4_sha256=sweep.inputs.WAVE4,
                      wave5_sha256=sweep.inputs.WAVE5, runner_sha256=build * 64,
                      build_log_sha256=build * 64, source_sha256=build * 64, diff_sha256=build * 64)
    plan = dict(provenance=provenance, streams=sweep.inputs.STREAMS, cases={}, mode="default",
                boot="PowerOn::ipl3_8mb_for_rom", ram_bytes=8388608, timeout_seconds=1200,
                cycles=[sweep.CONTROL, sweep.FULL], vi_limit=10_000)
    for source, size in (("tas", 4), ("swarm_attract", 0)):
        plan["cases"][source] = dict(
            source=source, cic_seed=63, cic="CIC-6102", controller_mask=1, tv=1, eeprom=4,
            historical_status=sweep.inputs.CLEAN, original_status=sweep.inputs.CLEAN,
            historical_vi=180, historical_sp=2, historical_rdp=1, historical_log_sha256=None,
            rom_sha256=str(0 if duplicate else size) * 64, pad_sha256=str(size + 1) * 64, pad_size=size)
    if changes:
        plan["cases"]["tas"].update(historical_status="Boot/CIC Blocker", historical_vi=0,
                                    historical_sp=0, historical_rdp=0)
        plan["cases"]["swarm_attract"].update(historical_status="IRQ Storm")
    (out / "plan.json").write_bytes(sweep.encoded(plan))
    pin = sweep.digest(out / "plan.json")
    if duplicate:
        return [str(out), pin, "e" * 64, str(out / "verify.log"), "f" * 64]
    rows = {}
    for steps in plan["cycles"]:
        for slug, case in plan["cases"].items():
            folder = out / str(steps) / slug
            folder.mkdir(parents=True)
            (folder / "stdout").write_text(log(steps, slug == "tas", crc, draw, changes and slug != "tas"))
            (folder / "stderr").touch()
            rows[slug] = sweep.receipt(folder, slug, case, pin, steps, rows.get(slug))
            (folder / "receipt.json").write_bytes(sweep.encoded(rows[slug]))
    report = sweep.summary(plan, rows)
    (out / "report.json").write_bytes(sweep.encoded(report))
    anchor = sweep.digest(out / "report.json")
    verify = dict(action="verify", groups=report["groups"], status=report["status"],
                  expected=plan["streams"], plan_sha256=pin, report_sha256=anchor,
                  started_utc="2026-01-01T00:00:00+00:00", finished_utc="2026-01-01T00:01:00+00:00",
                  jobs=1)
    (out / "verify.log").write_text(json.dumps(verify, sort_keys=True) + "\n")
    return [str(out), pin, anchor, str(out / "verify.log"), sweep.digest(out / "verify.log")]


class Report(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        streams = patch.object(sweep.inputs, "STREAMS", {"tas": 1, "swarm_attract": 1})
        streams.start()
        self.addCleanup(streams.stop)
        self.primary = fixture(self.root / "first", "c")
        self.repeat = fixture(self.root / "second", "d")

    def invoke(self, expected, repeat=None):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = main(["--primary", *self.primary, "--repeat", *(repeat or self.repeat)])
        self.assertEqual(rc, expected, err.getvalue())
        self.assertNotIn(str(self.root), out.getvalue() + err.getvalue())
        if rc == 1:
            self.assertFalse(out.getvalue())
            self.assertIn("subset", json.loads(err.getvalue())["status"])
            return
        return json.loads(out.getvalue())

    def test_closed_regression_gate(self):
        result = self.invoke(2)
        self.assertEqual(result["gates"], dict(active=True, clean=False, no_regression=False))
        self.assertEqual(result["diff"]["newly_nonclean"], ["swarm_attract"])
        self.assertEqual(result["groups"]["all"]["strict_gameplay"], 0)
        self.assertEqual(result["groups"]["tas"]["samples"], 1)
        self.assertEqual(result["groups"]["swarm_attract"]["polled"], 1)
        self.assertEqual(result["groups"]["swarm_attract"]["consumed"], 0)
        self.assertEqual(result, self.invoke(2))

    def test_positive_and_changed_frames(self):
        self.primary = fixture(self.root / "draw1", "c", draw=True)
        result = self.invoke(0, fixture(self.root / "draw2", "d", draw=True))
        self.assertEqual(result["raw_pairs"], 4)
        self.assertEqual(result["groups"]["all"]["strict_gameplay"], 2)
        self.assertEqual(result["groups"]["all"]["frame_changes"], 2)
        self.assertEqual(result["diff"]["newly_nonclean"], [])

    def test_core_and_identity(self):
        self.invoke(1, fixture(self.root / "core", "d", core="f"))
        duplicate = fixture(self.root / "duplicate", "d", duplicate=True)
        with self.assertRaisesRegex(ValueError, "duplicate or missing input"):
            verified(duplicate)
        self.invoke(1, duplicate)

    def test_invalid_or_duplicate(self):
        self.invoke(1, self.primary)
        for name in ("plan.json", "report.json", "verify.log", "20000000/tas/stdout",
                     "1000000000/tas/receipt.json", "1000000000/tas/stderr"):
            path = self.root / "second" / name
            initial = path.read_bytes()
            with self.subTest(file=name):
                path.unlink()
                self.invoke(1)
                path.write_bytes(initial + b"!")
                self.invoke(1)
                path.write_bytes(initial)
        (self.root / "second/1000000000/duplicate").mkdir()
        self.invoke(1)

    def test_pin_and_verifier(self):
        for index in (1, 2, 3, 4):
            other = self.repeat.copy()
            other[index] = self.primary[index]
            self.invoke(1, other)
        path = self.root / "second/plan.json"
        plan = json.loads(path.read_bytes())
        plan["provenance"]["source_sha256"] = "f" * 64
        path.write_bytes(sweep.encoded(plan))
        self.invoke(1)

    def test_activity_swaps(self):
        self.primary = fixture(self.root / "swap1", "c", changes=True)
        result = self.invoke(2, fixture(self.root / "swap2", "d", changes=True))
        self.assertEqual(result["historical"], dict(active=1, clean=0))
        self.assertEqual(result["groups"]["all"]["active"], 1)
        self.assertEqual(result["groups"]["all"]["clean"], 1)
        self.assertEqual(result["gates"], dict(active=False, clean=False, no_regression=False))
        self.assertEqual(result["diff"]["inactive_controls"], ["tas"])
        self.assertEqual(result["diff"]["newly_active"], ["tas"])
        self.assertEqual(result["diff"]["newly_clean"], ["tas"])
        self.assertEqual(result["diff"]["newly_inactive"], ["swarm_attract"])
        self.assertEqual(result["diff"]["newly_nonclean"], [])

    def test_edited_verification(self):
        for args in (self.primary, self.repeat):
            path = Path(args[3])
            raw = path.read_bytes()
            before = json.loads(raw)
            for change in (dict(jobs=2), dict(started_utc="2026-01-01T00:00:01+00:00")):
                path.write_text(json.dumps(before | change, sort_keys=True) + "\n")
                self.invoke(1)
            path.write_bytes(raw)
        for change in (dict(jobs=True), dict(jobs=0), dict(jobs=1.5), dict(jobs="1"),
                       dict(extra=1), dict(started_utc="2026-01-01T00:00:00Z"),
                       dict(finished_utc="2025-12-31T12:00:00+00:00"),
                       dict(finished_utc="2026-01-01T00:01:00+01:00")):
            path.write_text(json.dumps(before | change, sort_keys=True) + "\n")
            self.invoke(1, self.repeat[:4] + [sweep.digest(path)])

    def test_reused_verifier(self):
        other = fixture(self.root / "copy", "c")
        self.invoke(1, other)
        path = Path(other[3])
        path.unlink()
        path.hardlink_to(Path(self.primary[3]))
        self.invoke(1, other)

    def test_whole_log_comparison(self):
        self.invoke(1, fixture(self.root / "different", "e", 9))

    def test_conflicting_prefix(self):
        out = self.root / "second"
        folder = out / str(sweep.CONTROL) / "tas"
        (folder / "stdout").write_text(log(sweep.CONTROL, True, 9))
        plan = json.loads((out / "plan.json").read_bytes())
        row = sweep.receipt(folder, "tas", plan["cases"]["tas"], self.repeat[1], sweep.CONTROL, None)
        (folder / "receipt.json").write_bytes(sweep.encoded(row))
        with self.assertRaisesRegex(ValueError, "control trace divergence"):
            verified(self.repeat)
        self.invoke(1)
