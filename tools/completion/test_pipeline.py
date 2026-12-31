"""Synthetic all-quick evidence. The native image is never loaded or executed."""
from contextlib import redirect_stdout
from io import StringIO
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pipeline_records as pipeline

PIN = "b2e4c04c46bf1ea230e91c17345893a1a588bdf6f0047d76bb8e132f812d8899"
REVISION = "f53165dafa82e8fccf516527f797e8a7a9e4988d"
TOTALS = {"Base": 4746, "Timing": 1630, "Cycle": 9, "CP0-hazards": 5,
          "Poorly-understood-quirk": 5}
REGISTRATIONS = ["Running synthetic group...", "Running synthetic timing..."]
END = ("NEMU64_DONE reason=emux_exit steps=27 final_pc=0xFFFFFFFF80000470 status=0x241014E1 "
       "cause=0x1000002C epc=0xFFFFFFFF8000046C vi_intr=1 sp_task=0 cic_seed=0x3F\n")


def transcript(totals):
    lines = "\n".join(f"{name}: Failed 0 of {total} tests (100% success rate)"
                      for name, total in totals.items())
    return ("RATTLEN64_PIPELINE enabled\n" + "\n".join(REGISTRATIONS)
            + "\nFinished in 0.01s. " + lines + "\nSlowest tests:\n\n" + END).encode()


def fixture(test, totals):
    image = test.raw(b"synthetic all-quick" + bytes(4096))
    matrix = pipeline.matrix
    replaced = patch.dict(matrix.IMAGES, {"all-quick": (matrix.QUICK, 2_000_000_000, totals, image)})
    replaced.start()
    test.addCleanup(replaced.stop)
    cases = {f"synthetic-{name}-{i}": name for name, n in totals.items() for i in range(n)}
    review = dict(cic_seed=0x3F, reviewer="synthetic reviewer", cases=cases, registrations=REGISTRATIONS)
    build = pipeline.provenance(test.sha, test.sha, test.blob(review), "synthetic toolchain",
                                test.raw(b"synthetic build"))
    counts = {k: dict(failed=0, total=n) for k, n in totals.items()}
    result = dict(rom_sha256=image, max_steps=2_000_000_000, status="PASS", counts=counts,
                  steps=27, failed_lines=0)
    summary = dict(source=REVISION, runner_sha256=test.sha, pipeline=True,
                   domain="I_boot", reset="cold IPL3", memory_bytes=8388608,
                   controllers="none", timing="UNPINNED", results={"all-quick": result})
    receipt = dict(provenance_sha256=test.blob(build), exit_code=0, log_sha256=test.raw(transcript(totals)),
                   summary_sha256=test.blob(summary))
    evidence = test.blob(receipt)
    for case, category in cases.items():
        common = dict(gate="G2", suite="pipeline-test", case=case, mode="pipeline",
                      oracle="n64-systemtest/" + REVISION, binary_sha256=test.sha, input_sha256=image,
                      provenance_sha256=receipt["provenance_sha256"], category=category,
                      argv=["nemu64_runner", "all-quick.z64", "2000000000", "--pipeline"])
        test.plan.append(dict(common, requirements=["E05-REQ-04", "E05-REQ-05", "E05-REQ-06"]))
        test.rows.append(dict(common, status="pass", crates_sha256=test.sha, evidence_sha256=evidence))
    test.pipeline_data = review, build, summary, receipt


class Pipeline(unittest.TestCase):
    def test_native_producer(self):
        # Exercise the native JSON writer with a synthetic child and image.
        matrix = pipeline.matrix
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner, image, out = Path(sys.executable), root / "all-quick.z64", root / "matrix"
            image.write_text("import os, sys\n"
                             "assert sys.argv[1:] == ['2000000000', '--pipeline']\n"
                             f"os.write(1, {transcript(TOTALS).removesuffix(END.encode())!r})\n"
                             f"os.write(2, {END.encode()!r})\n")
            fixture = matrix.QUICK, 2_000_000_000, TOTALS, matrix.digest(image)
            with patch.dict(matrix.IMAGES, {"all-quick": fixture}):
                with redirect_stdout(StringIO()):
                    self.assertTrue(matrix.run(runner, root, out, matrix.GROUPS["quick"]))
                objects = {matrix.digest(f): f.read_bytes() for f in out.iterdir()}
                report = dict(summary_sha256=matrix.digest(out / "summary.json"),
                              log_sha256=matrix.digest(out / "all-quick.log"))
                pipeline.replay(objects.__getitem__, report, matrix.digest(runner), REGISTRATIONS, 0x3F)

    def test_image_seed(self):
        image = bytes(range(256)) * 17
        for crc, seed in ((0x6170A4A1, 63), (0x90BB6CB5, 63), (0x0B050EE0, 120),
                          (0x98BC2C86, 145), (0xACC8580A, 133), (0, 63)):
            with patch.object(pipeline.zlib, "crc32", return_value=crc) as compute:
                self.assertEqual(pipeline.image_seed(image), seed)
                compute.assert_called_once_with(image[64:4096])
        with self.assertRaises(ValueError):
            pipeline.image_seed(image[:4095])

    def test_native(self):
        self.assertEqual(pipeline.matrix.IMAGES["all-quick"][1:], (2_000_000_000, TOTALS, PIN))
        log = transcript(TOTALS)
        self.assertEqual(pipeline.native(log, REGISTRATIONS, 0x3F)["steps"], 27)
        with self.assertRaises(ValueError):
            pipeline.native(log.replace(b"seed=0x3F", b"seed=0xFF"), REGISTRATIONS, 0xFF)
        failed = log.replace(b"0 of 5 tests (100%", b"1 of 5 tests (80%", 1)
        reported = failed.replace(b"Finished in", b"Test 'probe' failed: mismatch\nFinished in")
        self.assertEqual(pipeline.matrix.outcome("all-quick", reported.decode())["status"], "FAIL")
        for bad in (failed, reported, log + b"suffix", log[:-1], log + END.encode(),
                    log.replace(b"emux_exit", b"budget"), log.replace(b"steps=27", b"steps=0"),
                    log.replace(b"27 ", b"2000000001 "), log.replace(b"27 ", b"027 "),
                    log.replace(b"sp_task=0 ", b""), log.replace(b"enabled", b"disabled"),
                    log.replace(b"Running synthetic timing...\n", b""),
                    log.replace(b"Running synthetic timing", b"Running synthetic group"),
                    log.replace(b"4746", b"4745"), log.replace(b"Timing", b"Cycle"),
                    log.replace(b"100%", b"99%"), log.replace(b"Finished in", b"Finished in 2s.\nFinished in")):
            with self.subTest(log=bad), self.assertRaises(ValueError):
                pipeline.native(bad, REGISTRATIONS, 0x3F)

    def test_contradictory_guest_output(self):
        log = transcript(TOTALS)
        for bad in (log.replace(b"Running synthetic group", b"n64-systemtest (base=0 timing=1)\nRunning synthetic group"),
                    log.replace(b"Slowest tests:", b"Slowest tests:\nFAIL"),
                    log.replace(b"Failed 0", b"Failed 00"),
                    log.replace(b"4746", b"04746")):
            self.assertEqual(pipeline.matrix.outcome("all-quick", bad.decode())["status"], "PASS")
            with self.subTest(log=bad), self.assertRaises(ValueError):
                pipeline.native(bad, REGISTRATIONS, 0x3F)

    def test_native_parser_blind_spots(self):
        for extra in (b"Base: Failed 0 of 4746 tests (100% success rate)",
                      b"Timing: Failed 1 of 1630 tests (99% success rate)",
                      b"NEMU64_DONE malformed", b"RATTLEN64_PIPELINE enabled", b"Test 'x' FAILED: error",
                      b"Running extra...", b"Slowest tests:", b"Finished in invalid"):
            log = transcript(TOTALS).replace(b"Slowest tests:", b"Slowest tests:\n" + extra)
            self.assertEqual(pipeline.matrix.outcome("all-quick", log.decode())["status"], "PASS")
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                pipeline.native(log, REGISTRATIONS, 0x3F)
