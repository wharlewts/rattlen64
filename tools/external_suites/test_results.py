"""Regression tests for runner outcome parsing without external ROMs."""
import subprocess
import unittest
from unittest.mock import patch

from generate_manifest import peterlemon_budgets
from run_external_suites import run_one_test, step_budget


DONE = "NEMU64_DONE reason=emux_exit steps=350776672 epc=0xFFFFFFFFFFFFFFFF\n"
BASE = "Finished in 7.44s. Base: Failed 0 of 4742 tests (100% success rate)\n"


def result(out, rc=0, bench=False, strict=False, pipeline=False):
    mech = "isviewer_systembench" if bench else "emux_xlog_and_isviewer"
    test = dict(id="fixture", suite="fixture", category="fixture",
                detection={"mechanism": mech}, rom_path=__file__)
    task = dict(test=test, runner_bin="fixture", runner_mode="nemu64_runner",
                cycles=500_000_000, timeout=1, strict_timing=strict, pipeline=pipeline)
    with patch("subprocess.run", return_value=subprocess.CompletedProcess([], rc, out, "")):
        return run_one_test(task)


class StepBudgets(unittest.TestCase):
    def test_timer_and_vi_group(self):
        for name in ("COP0Cause", "ExceptionCompareDisabled", "ExceptionCompareRegisters",
                     "ExceptionVIIntrDisabled", "CP1TIMINGNTSC", "CPUTIMINGNTSC"):
            with self.subTest(name=name):
                test = peterlemon_budgets(name, "timer")
                self.assertEqual(step_budget(test, False, 0), 90_000_000)
                self.assertEqual(step_budget(test, True, 0), 180_000_000)
                for pipeline in (False, True):
                    self.assertEqual(step_budget(test, pipeline, 42), 42)

    def test_unchanged_limits(self):
        normal = peterlemon_budgets("fixture", "cp0")
        fractal = peterlemon_budgets("fixture", "cp1_fractal")
        for pipeline in (False, True):
            self.assertEqual(step_budget(normal, pipeline, 0), 8_000_000)
            self.assertEqual(step_budget(fractal, pipeline, 0), 400_000_000)
            self.assertEqual(step_budget({"default_cycles": 51}, pipeline, 0), 51)
            self.assertEqual(step_budget({}, pipeline, 0), 20_000_000)


class Results(unittest.TestCase):
    def test_pipeline_acknowledgement(self):
        marked = "RATTLEN64_PIPELINE enabled\n" + BASE + DONE
        self.assertEqual(result(marked, pipeline=True)["status"], "PASS")
        self.assertEqual(result(marked)["status"], "ERROR")
        self.assertEqual(result(BASE + DONE, pipeline=True)["status"], "ERROR")

    def test_separate_base_totals(self):
        for total in (4742, 4746):
            report = result(BASE.replace("4742", str(total)) + DONE)
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["counts"]["Base"], dict(failed=0, total=total))

    def test_invalid_or_incomplete(self):
        for out in ("PASS\n" + DONE, BASE, BASE + DONE * 2, BASE + BASE + DONE,
                    BASE + DONE.replace("emux_exit", "budget"),
                    BASE.replace("4742", "0") + DONE, "NEMU64_ERROR\n" + BASE + DONE,
                    "n64-systemtest 3.0.0 (base=1 cycle=1)\n" + BASE + DONE,
                    "Test 'case' failed: comparison\n" + BASE + DONE):
            with self.subTest(log=out):
                self.assertNotEqual(result(out)["status"], "PASS")
        self.assertEqual(result(BASE + DONE, rc=1)["status"], "ERROR")

    def test_multiple_categories(self):
        timing = "Timing: Failed 5 of 7 tests (28% success rate)\n"
        report = result("PASS\n" + BASE + timing + DONE)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["counts"]["Timing"]["failed"], 5)

    def test_strict_timing_requires_measurements(self):
        bench = "*** test [1]\nBenchmarks done\n" + DONE
        self.assertEqual(result(bench, bench=True)["status"], "PASS")
        self.assertEqual(result(bench, bench=True, strict=True)["status"], "FAIL")
        timed = bench.replace("Benchmarks done", "Diff: +1 (+1.0%)\nBenchmarks done")
        self.assertEqual(result(timed, bench=True, strict=True)["status"], "PASS")
