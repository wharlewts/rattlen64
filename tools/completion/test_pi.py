"""Synthetic PI evidence only. Never use these records for a release."""
from hashlib import sha256
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pi_records as pi
import pi_stage


def success():
    offsets = b"".join(f"Offsets: RAM=0x{x:x}, ROM=0x0...\n".encode()
                       for x in range(0x780, 0x800, 2))
    return (b"RATTLEN64_PIPELINE enabled\nPI_DMA_TEST -- Running test\n\n" + offsets
            + b"Test finished\nSUCCESS\n\nNEMU64_DONE reason=budget steps=1000000000 "
            + b"final_pc=0xFFFFFFFF80000470 status=0x241014E1 cause=0x1000002C "
            + b"epc=0xFFFFFFFF8000046C vi_intr=2000 sp_task=0 cic_seed=0x3F\n")


ARCHIVE = bytes(512) + struct.pack(">HHIII", 105, 120, 8, 2, 127) + bytes(512)
TRACE = b"""PI 1 3147648 268613328 0
COUNT 2 2147555068 4294967292
COUNT 41 2147555080 100
PI 50 3147648 268613328 0
COUNT 51 2147555068 200
COUNT 86 2147555080 305
PI 100 3147648 268613328 0
COUNT 101 2147555068 400
COUNT 136 2147555080 507
PI 150 3147648 268613328 0
COUNT 151 2147555068 600
COUNT 190 2147555080 707
PI 250 3147656 268613330 7
"""


def native_inputs(rom, runner, store):
    name = "rasky-pi-dma"
    fixture = dict(suite=name, id=name + "/pi_dma_test", category="pi")
    result = dict(fixture, status="PASS", offset_blocks=64, timing_failures=0, other_failures=0,
                  detail="offsets=64 timing_failures=0 other_failures=0 timing_cutoff=0",
                  timing_cutoff=False, timing_measurements=[], fail_lines=[],
                  step_budget=1000000000, stdout_sha256=sha256(success()).hexdigest(), rom_sha256=rom,
                  tail="\n".join(success().decode().splitlines()[-8:]))
    fixture.update(sha256=rom, source_revision="fea460b063f6f3069c67ff8c6c200455f2224db0",
                   default_cycles=500000000, pipeline_cycles=1000000000,
                   recommended_runner="nemu64_runner", detection=dict(mechanism="isviewer_pi_dma"))
    return dict(manifest_sha256=store(dict(tests=[fixture])), suites_requested=[name], pipeline=True,
                nemu_runner_sha256=runner, total=1, total_pass=1, total_fail=0, status_counts={"PASS": 1},
                summary_by_suite={name: {"pass": 1, "fail": 0, "total": 1}}, results=[result])


class Pi(unittest.TestCase):
    def test_stage(self):
        with TemporaryDirectory() as root:
            out = Path(root) / "stage"
            pi_stage.stage(out)
            self.assertTrue((out / pi_stage.RUNNER / "src/main.rt").is_file())
            for path in out.rglob("*"):
                if path.is_file():
                    self.assertTrue(path.suffix in {".rt", ".antt"}
                                    or path.name in {"Rattle.json", "maraca.toml"})
            with self.assertRaises(FileExistsError):
                pi_stage.stage(out)
            with self.assertRaisesRegex(ValueError, "outside"):
                pi_stage.stage(pi_stage.ROOT)

    def test_inventory(self):
        data = ARCHIVE * 24512
        with self.assertRaisesRegex(ValueError, "archive"):
            list(pi.inventory(data))
        with patch.object(pi, "GOLDEN", sha256(data).hexdigest()):
            rows = list(pi.inventory(data))
        self.assertEqual(len({r[0] for r in rows}), 24512)
        self.assertEqual(rows[0], ("ram-780-rom-0-size-1", 0x300780, 1, 0x300788, 0x1002b6d2, 105, 120, 95, 132))
        self.assertEqual(rows[382][0], "ram-780-rom-0-size-383")
        self.assertEqual(rows[383][0], "ram-782-rom-0-size-1")
        self.assertEqual(rows[-1][:3], ("ram-7fe-rom-0-size-383", 0x3007fe, 383))

    def test_native(self):
        log = success()
        self.assertEqual(pi.native(log)["timing_measurements"], [])
        for before, after in ((b"RATTLEN64_PIPELINE enabled\n", b""),
                              (b"PI_DMA_TEST", b"RATTLEN64_PIPELINE enabled\nPI_DMA_TEST"),
                              (b"0x780", b"0x782"), (b"SUCCESS", b"8 failures"),
                              (b"Test finished", b"Skipping rest of this test\nTest finished"),
                              (b"Test finished", b"Exception storm detected\nTest finished"),
                              (b"1000000000", b"500000000"), (b"sp_task=0", b""),
                              (b"0x3F\n", b"0x3F\nother\n")):
            self.assertIn(before, log)
            with self.subTest(before=before), self.assertRaises(ValueError):
                pi.native(log.replace(before, after))

    def test_trace(self):
        with patch.object(pi, "OFFSETS", [0x780]), patch.object(pi, "SIZES", [1]), \
                patch.object(pi, "GOLDEN", sha256(ARCHIVE).hexdigest()):
            self.assertEqual(pi.replay(ARCHIVE, TRACE), ({"ram-780-rom-0-size-1": 105}, 0))
            # The first read is step 2. The shortest legal return is step 13.
            for step in (13, 17):
                with self.subTest(step=step):
                    valid = TRACE.replace(b"COUNT 41 ", f"COUNT {step} ".encode())
                    self.assertEqual(pi.replay(ARCHIVE, valid), pi.replay(ARCHIVE, TRACE))
            for step in (3, 12, 14, 40):
                with self.subTest(step=step), self.assertRaisesRegex(ValueError, "Count spacing"):
                    pi.replay(ARCHIVE, TRACE.replace(b"COUNT 41 ", f"COUNT {step} ".encode()))
            interrupts = TRACE.replace(b"PI 50", b"COUNT 43 2147559000 146\nPI 50")
            self.assertEqual(pi.replay(ARCHIVE, interrupts), pi.replay(ARCHIVE, TRACE))
            self.assertEqual(pi.replay(ARCHIVE, TRACE.replace(b"5080 707", b"5080 687")),
                             ({"ram-780-rom-0-size-1": 100}, 1))
            for before, after in ((b"PI 1 ", b"PI 01 "), (b"PI 50 ", b"PI 40 "),
                                  (b"3147648", b"3147650"), (b"268613328", b"268613330"),
                                  (b"328 0", b"328 1"), (b"330 7", b"330 8"),
                                  (b"COUNT 2 ", b"COUNT +2 "), (b"COUNT 41 2147555080 100\n", b""),
                                  (b"COUNT 41", b"COUNT 20 2147555068 99\nCOUNT 41"),
                                  (b"COUNT 41 2147555080 100", b"COUNT 41 2147555080 65536"),
                                  (b"COUNT 190 2147555080 707", b"COUNT 190 2147555080 950"),
                                  (b"COUNT 2 ", b"COUNT 3 "), (b"2147555068", b"2147555080"),
                                  (b"2147555080", b"2147559000"),
                                  (b"PI 50", b"COUNT 43 2147555080 133\nPI 50"),
                                  (b"PI 250", b"PI 1000000000"),
                                  (b"PI 250", b"PI 200 3147648 268613328 0\nPI 250")):
                self.assertIn(before, TRACE)
                with self.subTest(before=before), self.assertRaises(ValueError):
                    pi.replay(ARCHIVE, TRACE.replace(before, after, 1))
            for bad in (b"", TRACE[:-1], TRACE + b"PI 260 3147648 268613328 0\n", TRACE + b"other\n"):
                with self.assertRaises(ValueError):
                    pi.replay(ARCHIVE, bad)
