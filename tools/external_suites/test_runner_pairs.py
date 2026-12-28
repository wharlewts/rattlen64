"""Synthetic host controls for the pinned runner outputs."""
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from run_external_suites import run_one_test
from verify_runner_pairs import compare, INVENTORY, INVENTORY_SHA256, pair_cases


STDOUT = (b"ROM_RESULT boot_pc=0x80001000 final_pc=0xFFFFFFFF80001D50 "
          b"steps=12 halt=budget vi_origin=0x00100000 vi_width=320 "
          b"fb_phys=0x100000 fb_nonbg=27 r30=0x0000000000000000\n")
FRAME = bytes(range(8))


class Replay(unittest.TestCase):
    def setUp(self):
        self.digest = sha256(Path(__file__).read_bytes()).hexdigest()
        self.row = dict(image="fixture", sha256=self.digest, width="2", height="1",
                        step_budget="12", steps="12", halt="budget",
                        stdout_sha256=sha256(STDOUT).hexdigest(), frame_sha256=sha256(FRAME).hexdigest())
        self.test = dict(id="fixture", rom_path=__file__, sha256=self.digest,
                         recommended_runner="rom_runner", suite="fixture", category="fixture",
                         detection=dict(width=2, height=1, mechanism="framebuffer_visual_nonbg"))

    def test_inventory_pin(self):
        self.assertEqual(sha256(INVENTORY.read_bytes()).hexdigest(), INVENTORY_SHA256)
        with INVENTORY.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 242)
        self.assertEqual(sum(int(r["steps"]) for r in rows), 4_660_144_300)

    def test_reject_missing_duplicate_swapped_and_changed_geometry(self):
        rows = [self.row]
        other = dict(self.test, id="other", sha256="a" * 64)
        for tests in ([], [self.test] * 2, [self.test, other], [other],
                      [dict(self.test, id="other")], [dict(self.test, detection=dict(width=1, height=2))]):
            with self.subTest(tests=tests), self.assertRaises(ValueError):
                pair_cases(rows, tests)
        with self.assertRaises(ValueError):
            pair_cases(rows * 2, [self.test, other])

    def test_stale_input(self):
        with patch("subprocess.run") as run:
            item = compare("fixture", (dict(self.row, sha256="0"*64), Path(__file__)))
            self.assertEqual(item["status"], "error")
            run.assert_not_called()

    def launch(self, stdout=STDOUT, frame=FRAME, stderr=b""):
        def fixture(cmd, **kwargs):
            self.assertEqual(cmd[2], "12")
            Path(cmd[3]).write_bytes(frame)
            return subprocess.CompletedProcess(cmd, 0, stdout, stderr)
        return patch("subprocess.run", side_effect=fixture)

    def test_output_and_frame_controls(self):
        pair, = pair_cases([self.row], [self.test])
        for stdout, frame, changed in [(STDOUT, FRAME, []), (STDOUT.replace(b"\n", b"\r\n"), FRAME, ["stdout_sha256"]),
                                       (STDOUT, FRAME[::-1], ["frame_sha256"])]:
            with self.launch(stdout, frame):
                item = compare("fixture", pair)
                self.assertEqual(item["changed"], changed)
                self.assertEqual(item["status"], "mismatch" if changed else "matched")

    def test_malformed_capture(self):
        pair, = pair_cases([self.row], [self.test])
        for options in (dict(stdout=STDOUT*2), dict(frame=FRAME[:-1]), dict(stderr=b"unexpected")):
            with self.launch(**options):
                self.assertEqual(compare("fixture", pair)["status"], "error")

    def test_external_report_uses_same_digest(self):
        task = dict(test=self.test, runner_bin="fixture", runner_mode="rom_runner",
                    cycles=12, timeout=1, strict_timing=False)
        with self.launch():
            report = run_one_test(task)
        self.assertEqual(report["status"], "PASS")
        for field in ("stdout_sha256", "frame_sha256"):
            self.assertEqual(report[field], self.row[field])
