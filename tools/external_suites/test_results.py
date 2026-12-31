"""Regression tests for runner outcome parsing without external ROMs."""
import hashlib
import tempfile
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from generate_manifest import finalize_entries, peterlemon_budgets
from run_external_suites import pi_dma_verdict, require_inventory, n64_test_passed, read_hex_count, run_one_test, step_budget


DONE = "NEMU64_DONE reason=emux_exit steps=350776672 epc=0xFFFFFFFFFFFFFFFF\n"
BASE = "Finished in 7.44s. Base: Failed 0 of 4742 tests (100% success rate)\n"


def result(out, rc=0, bench=False, strict=False, pipeline=False, category="fixture"):
    mech = "isviewer_systembench" if bench else "emux_xlog_and_isviewer"
    test = dict(id="fixture", suite="fixture", category=category,
                detection={"mechanism": mech}, rom_path=__file__,
                sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    task = dict(test=test, runner_bin="fixture", runner_mode="nemu64_runner",
                cycles=500_000_000, timeout=1, strict_timing=strict, pipeline=pipeline)
    with patch("subprocess.run", return_value=subprocess.CompletedProcess([], rc, out.encode(), b"")):
        return run_one_test(task)


class Inventory(unittest.TestCase):
    def test_inventory_prevents_silent_omissions(self):
        tasks = [dict(test=dict(id="probe", sha256="abc", detection=dict(mechanism="text")), cycles=99)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "inventory.csv"
            header = "id,sha256,check,png_sha256,default_limit,pipeline_limit\n"
            row = "probe,abc,text,,42,99\n"
            path.write_text(header + row)
            require_inventory(tasks, path, True)
            for subset in [[], tasks + tasks]:
                with self.assertRaises(ValueError):
                    require_inventory(subset, path, True)
            with self.assertRaises(ValueError):
                require_inventory(tasks, path, False)
            for bad in (row + row, row.replace("abc", "xyz"), row.replace("text", "image")):
                path.write_text(header + bad)
                with self.assertRaises(ValueError):
                    require_inventory(tasks, path, True)

    def test_distinguishes_single_and_double(self):
        tests = [dict(id="group/math", source_rel=f"{v}/math.N64", detection={})
                 for v in ("Single", "Double")]
        finalize_entries(tests)
        self.assertEqual([t["id"] for t in tests], ["group/math/Single", "group/math/Double"])
        with self.assertRaises(ValueError):
            finalize_entries([tests[0].copy(), tests[0].copy()])

    def test_stale_reference(self):
        test = dict(id="group/image", suite="fixture", category="fixture",
                    detection={"ref_png": __file__}, rom_path=__file__,
                    sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        finalize_entries([test])
        self.assertEqual(test["detection"]["ref_png_sha256"], test["sha256"])
        test["detection"]["ref_png_sha256"] = "0" * 64
        with patch("subprocess.run") as launch:
            result = run_one_test({"test": test})
            launch.assert_not_called()
        self.assertEqual(result["status"], "ERROR")


class PiDmaVerdict(unittest.TestCase):
    def test_pi_dma_rejects_unpinned_manifest(self):
        rom = Path(__file__)
        test = dict(id="fixture", suite="rasky-pi-dma", category="pi",
                    detection={"mechanism": "isviewer_pi_dma"}, rom_path=str(rom),
                    sha256=hashlib.sha256(rom.read_bytes()).hexdigest())
        result = run_one_test({"test": test})
        self.assertEqual(result["status"], "ERROR")
        self.assertIn("pinned PI DMA", result["detail"])

    def setUp(self):
        offsets = "\n".join(f"Offsets: RAM=0x{i:x}, ROM=0x0..." for i in range(0x780, 0x800, 2))
        self.output = f"PI_DMA_TEST -- Running test\n{offsets}\nTest finished\nSUCCESS\n" \
                      "NEMU64_DONE reason=budget steps=1000000000 final_pc=0xFFFFFFFF80000470\n"

    def test_complete_success(self):
        verdict = pi_dma_verdict(self.output, 1_000_000_000)
        self.assertEqual((verdict["status"], verdict["offset_blocks"]), ("PASS", 64))

    def test_complete_timing_failure_with_cutoff(self):
        failure = "ERROR on timing of DMA of size 3.\nFound:  118\nExpect: [133 .. 153]\n"
        cutoff = "FATAL: Too many timing errors, disabling checks\n"
        output = self.output.replace("Test finished\nSUCCESS", failure * 8 + cutoff + "Test finished\n8 failures")
        verdict = pi_dma_verdict(output, 1_000_000_000)
        self.assertEqual((verdict["status"], verdict["timing_failures"], verdict["timing_cutoff"]),
                         ("FAIL", 8, True))
        self.assertEqual(verdict["timing_measurements"][0]["observed_count_ticks"], 118)
        self.assertEqual(verdict["timing_measurements"][0]["hardware_min_count_ticks"], 133)

    def test_complete_register_failure(self):
        output = self.output.replace("Test finished\nSUCCESS",
                                     "ERROR on PI_DRAM_ADDR_REG after DMA of size 2.\nTest finished\n1 failures")
        verdict = pi_dma_verdict(output, 1_000_000_000)
        self.assertEqual((verdict["status"], verdict["other_failures"]), ("FAIL", 1))

    def test_missing_or_inconsistent_evidence(self):
        replacements = (
            ("PI_DMA_TEST -- Running test\n", ""),
            ("Offsets: RAM=0x7fe, ROM=0x0...\n", ""),
            ("Offsets: RAM=0x7fe, ROM=0x0...\n", "Offsets: RAM=0x7fc, ROM=0x0...\n"),
            ("Test finished\nSUCCESS\n", ""),
            ("Test finished\nSUCCESS", "FATAL: Too many timing errors, disabling checks\nTest finished\nSUCCESS"),
            ("Test finished\nSUCCESS", "ERROR on timing of DMA of size 3.\nTest finished\nSUCCESS"),
            ("Test finished\nSUCCESS", "ERROR on timing of DMA of size 3.\nTest finished\n1 failures"),
            ("SUCCESS\n", "SUCCESS\nSUCCESS\n"),
            ("reason=budget steps=1000000000", "reason=budget steps=12"),
        )
        for before, after in replacements:
            with self.subTest(before=before, after=after):
                self.assertEqual(pi_dma_verdict(self.output.replace(before, after), 1_000_000_000)["status"],
                                 "ERROR")


class TimingGlyphs(unittest.TestCase):
    def test_complete_tiles_only(self):
        frame = bytearray(640 * 480 * 4)
        glyphs = {}
        for index, digit in enumerate("1234ABCD"):
            line = bytes([index + 1]) * 32
            glyphs[line * 8] = digit
            for y in range(24, 32):
                start = 4 * (y * 640 + 448 + index * 8)
                frame[start:start + 32] = line
        self.assertEqual(read_hex_count(frame, glyphs, 0), 0x1234ABCD)
        frame[start + 31] ^= 1
        with self.assertRaises(ValueError):
            read_hex_count(frame, glyphs, 0)


class GuestRegister(unittest.TestCase):
    def test_completion_requires_three_signals(self):
        det = dict(pass_text="Passed all tests!", fail_prefix="Failed test 0x", r30_pass_value=-1)
        lines = [det["pass_text"]]
        out = "ROM_RESULT steps=7 halt=self_loop r30=0xFFFFFFFFFFFFFFFF\n"
        self.assertTrue(n64_test_passed(out, lines, det))
        for bad in (out + out, out.replace("self_loop", "budget"), out.split(" r30")[0],
                    out.replace("FFFFFFFFFFFFFFFF", "00000000FFFFFFFF"), out.replace("F", "0")):
            self.assertFalse(n64_test_passed(bad, lines, det))
        for bad in ([], lines + ["Failed test 0x1"], lines + ["Actual: value"]):
            self.assertFalse(n64_test_passed(out, bad, det))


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
    def test_digest_precedes_newline_normalization(self):
        raw = (BASE + DONE).replace("\n", "\r\n")
        report = result(raw)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["stdout_sha256"], hashlib.sha256(raw.encode()).hexdigest())
        self.assertNotEqual(result(BASE + DONE)["stdout_sha256"], report["stdout_sha256"])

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

    def test_guest_integer_success_rate(self):
        from run_external_suites import systemtest_counts
        summary = BASE.replace("0 of 4742", "5 of 7")
        self.assertFalse(systemtest_counts(summary + DONE))
        self.assertFalse(systemtest_counts(summary.replace("100%", "29%") + DONE))
        self.assertEqual(systemtest_counts(summary.replace("100%", "28%") + DONE),
                         {"Base": {"failed": 5, "total": 7}})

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
        self.assertEqual(result(timed, bench=True, strict=True)["status"], "FAIL")
        timed = timed.replace("Diff:", "Expected: 100 CPU cycles\nFound: 101 CPU cycles\nDiff:")
        self.assertEqual(result(timed, bench=True, strict=True)["status"], "PASS")
        for bad in (timed.replace("101 CPU", "101 RCP"), timed + DONE,
                    timed.replace("+1.0%", "+9.0%"), timed.replace("101", "199")):
            self.assertEqual(result(bad, bench=True, strict=True)["status"], "FAIL")

    def test_changed_rom_rejected_before_execution(self):
        test = dict(id="stale", suite="fixture", category="fixture", rom_path=__file__, sha256="0" * 64)
        with patch("subprocess.run") as launch:
            result = run_one_test({"test": test})
            launch.assert_not_called()
        self.assertEqual(result["status"], "ERROR")
        self.assertEqual(result["rom_sha256"], hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


class RspCompletion(unittest.TestCase):
    def run_slice(self, log, pipeline=False, strict=False):
        prefix = "RATTLEN64_PIPELINE enabled\n" if pipeline else ""
        return result(prefix + log + "Benchmarks done\n" + DONE, bench=True,
                      strict=strict, pipeline=pipeline, category="rsp")

    completed = ("n64-systembench [slice:rsp] v2 is alive\n"
                 "*** RSP bench_rsp [2097152]\nRSP loop:    6291474 COP0 cycles\n"
                 "DP_CLOCK:    16777215 ->       1 (delta 2)\nSP_STATUS: 67\n")

    def test_completion_and_wrap(self):
        report = self.run_slice(self.completed, pipeline=True)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["benchmarks"][0]["dp_delta"], 2)
        self.assertEqual(self.run_slice(self.completed, strict=True)["status"], "FAIL")

    def test_legacy_rom_requires_rebuild(self):
        legacy = self.completed.replace(" v2", "").replace("SP_STATUS: 67\n", "")
        report = self.run_slice(legacy)
        self.assertEqual(report["status"], "ERROR")
        self.assertIn("Rebuild sysbench_rsp.z64", report["detail"])

    def test_invalid_witness(self):
        for log in (self.completed.replace("67\n", "1\n"),
                    self.completed.replace("67\n", "99\n"),
                    self.completed.replace("SP_STATUS: 67\n", ""),
                    self.completed + "SP_STATUS: 67\n",
                    self.completed.replace("delta 2", "delta 1"),
                    self.completed.replace("6291474", "0")):
            with self.subTest(log=log):
                self.assertEqual(self.run_slice(log)["status"], "ERROR")

    def test_non_pipeline_clock(self):
        log = self.completed.replace("16777215 ->       1 (delta 2)", "0 -> 0 (delta 0)")
        self.assertEqual(self.run_slice(log)["status"], "PASS")
        self.assertEqual(self.run_slice(log, pipeline=True)["status"], "ERROR")
