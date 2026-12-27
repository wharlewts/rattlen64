"""Geometry, reference, rounding and staging controls. No probe inputs."""
import tempfile
import unittest
from pathlib import Path

from oracle import expected, pieces, check, requests
import stage_rows
import summarize


class Timing(unittest.TestCase):
    def test_reference_points(self):
        for mode in ("rows", "pages"):
            for write, first, strided in ((False, 35, 136), (True, 34, 102)):
                self.assertEqual(expected(mode, write, 7, 0), first)
                self.assertEqual(expected(mode, write, 0x807007, 0), strided)

    def test_distinguishes_equal_payloads(self):
        for mode in stage_rows.MODES:
            for write in (False, True):
                self.assertGreater(expected(mode, write, 0x2007, 0),
                                   expected(mode, write, 23, 0))

    def test_one_restart_at_exact_boundary(self):
        for address in (2040, 0xFFFFFF):
            self.assertEqual(pieces(15, address, True), [8, 8])
            self.assertEqual(pieces(0x1007, address, True), [8, 8])
            self.assertEqual(pieces(0x1007, address, False), [8, 8])
            self.assertEqual(pieces(15, address, False), [16])
            for write in (False, True):
                self.assertEqual(expected("pages", write, 15, address),
                                 expected("pages", write, 0x1007, address))

    def test_split_and_stride(self):
        self.assertEqual(pieces(4095, 2040, True), [8, 2048, 2040])
        self.assertEqual(pieces(0x80100F, 2016, True), [16, 8, 8])
        self.assertEqual(pieces(0x100F, 2016, True), [16, 16])
        self.assertEqual(pieces(0xFFFFFFFF, 0xFFFFFFFF, False), [4096] * 256)

    def test_read_and_write_asymmetry(self):
        self.assertEqual(expected("directional", False, 15, 0), 36)
        self.assertEqual(expected("directional", False, 15, 2040), 49)
        self.assertEqual(expected("directional", True, 15, 0), 26)
        self.assertEqual(expected("directional", True, 15, 2040), 26)

    def test_ties_round_up(self):
        # 64 extra write beats cost 64 * 296 / 256 = 74 exactly.
        self.assertEqual(expected("rows", True, 519, 0), 108)
        # 16 extra write beats cost 18.5 ticks.
        self.assertEqual(expected("rows", True, 135, 0), 53)

    def test_matrix_integrity(self):
        self.assertEqual(len(set(requests())), 36864)
        with self.assertRaises(ValueError):
            check("rows", ["0,0,34,35"])
        with self.assertRaises(ValueError):
            check("rows", ["0,0,35,34"])


class Published(unittest.TestCase):
    def test_paired_stability(self):
        rows = summarize.published()
        self.assertTrue(all(r["directional_polls"] == r["directional_paired_polls"]
                            for r in rows))
        drift = [abs(r["directional_count"] - r["directional_paired_count"]) for r in rows]
        self.assertEqual((sum(drift), max(drift)), (14, 1))

    def test_controls(self):
        rows = [row for row in summarize.published() if row["profile"] in ("dma48", "dma52")]
        for mode in stage_rows.MODES:
            self.assertEqual(summarize.baseline.score(rows, mode)[:2], [72, 72])

    def test_only_named_profiles(self):
        self.assertEqual(set(summarize.PINS["roms"]),
                         set(summarize.baseline.PROFILES + summarize.EXTRA))


class Stage(unittest.TestCase):
    def test_four_isolated_copies(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base"
            stage_rows.frozen.stage(base, ["deferred"])
            source = Path("tools/experiment_n64/src/sp_timing.rt")
            original = (base / source).read_text()
            for mode in stage_rows.MODES:
                path = Path(tmp) / mode
                stage_rows.stage(path, mode)
                self.assertIn(f"SP_TRIAL mode={mode}",
                              (path / f"tools/{mode}/src/main.rt").read_text())
                self.assertNotIn("MODEL_CALL", (path / "tools/matrix/src/main.rt").read_text())
                self.assertNotEqual(original, (path / source).read_text())
                self.assertEqual((path / "crates/n64/src/lib.rt").read_bytes(),
                                 (base / "crates/n64/src/lib.rt").read_bytes())
            self.assertEqual((base / source).read_text(), original)


if __name__ == "__main__":
    unittest.main()
