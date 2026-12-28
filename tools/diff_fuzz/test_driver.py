"""Host-only driver checks. No native compilation or simulator required."""
from collections import defaultdict
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
from subprocess import CompletedProcess
import unittest
from unittest.mock import patch

import run_diff_fuzz as driver


class DriverTests(unittest.TestCase):
    def test_reports_late_opcodes_after_many_failures(self):
        tags = ["first"] * 201 + ["last"]
        output = [CompletedProcess([], 0, stdout=s * len(tags)) for s in ("1\n", "2\n")]
        with patch.object(driver.subprocess, "run", side_effect=output):
            _, counts, samples = driver._run_shard(("test", 0, "r", "o", ["in"] * len(tags), tags))
        self.assertEqual(dict(counts), {"first": 201, "last": 1})
        self.assertEqual([r[0] for r in samples], ["first"] * 5 + ["last"])

    def test_empty_or_incomplete_results_rejected(self):
        for vectors, tags in (([], []), (["x"], []), (["x"], ["a", "b"])):
            with self.assertRaises(ValueError):
                driver.execute_parallel_track("test", "r", "o", vectors, tags, 1)
        for text in ("", "\n", "ok\nextra\n"):
            with patch.object(driver.subprocess, "run", return_value=CompletedProcess([], 0, stdout=text)):
                with self.assertRaises(RuntimeError):
                    driver._run_shard(("test", 0, "r", "o", ["in"], ["test"]))

    def test_existing_directory_survives(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "keep"
            marker.write_text("untouched")
            with patch("sys.argv", ["driver", "--build-dir", tmp]), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as error:
                    driver.main()
            self.assertEqual(error.exception.code, 2)
            self.assertEqual(marker.read_text(), "untouched")

    def test_mismatch_is_reported_before_failure(self):
        def fixture(track, *args):
            bad = int(track == "vr4300_cpu")
            return dict(vectors_tested=1, mismatches=bad, passed=1-bad, raw_mismatches=[],
                        elapsed_sec=1, vectors_per_sec=1)

        def vectors(**kwargs):
            return ["input"], ["op"]

        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "result.json"
            build = Path(tmp) / "build"
            argv = ["driver", "--seed-xor", "0x7", "--report", str(report), "--build-dir", str(build)]
            with (patch("sys.argv", argv), redirect_stdout(StringIO()),
                  patch.object(driver, "setup_isolated_build", return_value=defaultdict(str)),
                  patch.object(driver, "execute_parallel_track", side_effect=fixture),
                  patch.object(driver, "generate_rsp_vectors", side_effect=vectors) as rsp,
                  patch.object(driver, "generate_fpu_vectors", side_effect=vectors),
                  patch.object(driver, "generate_cpu_vectors", side_effect=vectors)):
                with self.assertRaises(SystemExit) as error:
                    driver.main()
            self.assertEqual(error.exception.code, 1)
            result = json.loads(report.read_text())
            self.assertEqual(result["total_mismatches"], 1)
            self.assertEqual(result["seeds"]["rsp_vu"], 0x52535001 ^ 7)
            rsp.assert_called_once_with(seed=result["seeds"]["rsp_vu"], per_op=3000)
            self.assertFalse(build.exists())


class ReleaseTests(unittest.TestCase):
    def test_build_once_and_validate_all_reports(self):
        from test_check_masks import report

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "reports"
            build = Path(tmp) / "build"
            argv = ["driver", "--release-masks", str(out), "--build-dir", str(build)]

            def record(args, bins, mask, path, start):
                self.assertEqual(path, out / f"{mask}.json")
                path.write_text(json.dumps(report(mask)))

            with (patch("sys.argv", argv), redirect_stdout(StringIO()),
                  patch.object(driver, "setup_isolated_build") as setup,
                  patch.object(driver, "run_mask", side_effect=record) as run):
                driver.main()
            setup.assert_called_once()
            self.assertEqual(run.call_count, 64)
            self.assertFalse(build.exists())
            self.assertEqual(len(list(out.glob("*.json"))), 64)

    def test_invalid_release_report_stops_acceptance(self):
        from test_check_masks import report

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "reports"
            build = Path(tmp) / "build"
            argv = ["driver", "--release-masks", str(out), "--build-dir", str(build)]

            def record(args, bins, mask, path, start):
                path.write_text(json.dumps(report(mask % 63)))

            with (patch("sys.argv", argv), redirect_stdout(StringIO()),
                  patch.object(driver, "setup_isolated_build"),
                  patch.object(driver, "run_mask", side_effect=record)):
                with self.assertRaisesRegex(ValueError, "duplicate mask"):
                    driver.main()
            self.assertFalse(build.exists())
            self.assertTrue((out / "63.json").exists())

    def test_invalid_output_and_options_rejected_before_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "reports"
            build = Path(tmp) / "build"
            for extra in (["--seed-xor", "0"], ["--report", "one"], ["--rsp-per-op", "1"]):
                argv = ["driver", "--release-masks", str(out)] + extra
                with patch("sys.argv", argv), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    driver.main()
            argv = ["driver", "--release-masks", str(build / "reports"), "--build-dir", str(build)]
            with patch("sys.argv", argv), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                driver.main()
            out.mkdir()
            argv = ["driver", "--release-masks", str(out), "--build-dir", str(build)]
            with (patch("sys.argv", argv), redirect_stdout(StringIO()),
                  patch.object(driver, "setup_isolated_build") as setup):
                with self.assertRaises(FileExistsError):
                    driver.main()
                setup.assert_not_called()
            self.assertTrue(out.exists())
            self.assertFalse(build.exists())
