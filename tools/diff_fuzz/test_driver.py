"""Host-only driver checks. No native compilation or simulator required."""
from collections import defaultdict
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run_diff_fuzz as driver


class DriverTests(unittest.TestCase):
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
