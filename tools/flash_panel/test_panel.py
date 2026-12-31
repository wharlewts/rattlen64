from io import BytesIO
import unittest

from tools.flash_panel.panel import compare_transactions, project
from tools.save_experiment.replay import LABEL

WRITE = b"SAVE 3 4 1 134283264 4 3523215360 0 15\n"
READ = b"SAVE 8 4 0 134217728 4 4294967295 0 15\n"
READY = b"SAVE 8 4 0 134217728 4 9175180 0 15\n"
DMA = b"DMA 9 4 1 134217728 0 7 15 0 134217736 8 0 1\n"


class Panel(unittest.TestCase):
    def test_equal_prefix_then_read(self):
        diff = compare_transactions(BytesIO(WRITE + READ), BytesIO(LABEL + WRITE + READY))
        self.assertEqual((diff["matched"], diff["cycle"], diff["values"]), (1, 8, [4294967295, 9175180]))

    def test_dma(self):
        diff = compare_transactions(BytesIO(DMA), BytesIO(DMA.replace(b" 1\n", b" 3\n")))
        self.assertEqual(diff["values"], [[0, 1], [0, 3]])

    def test_no_comparable_response(self):
        self.assertIsNone(compare_transactions(BytesIO(READ), BytesIO(READ)))
        for other in (b"", READY.replace(b"8 ", b"9 ", 1), WRITE, READY.replace(b" 4 ", b" 8 ", 1)):
            with self.assertRaises(ValueError):
                compare_transactions(BytesIO(READ), BytesIO(other))

    def test_strict_trace(self):
        for trace in (LABEL + LABEL, READ + WRITE, WRITE + DMA, READ.replace(b"8 ", b"08 ", 1),
                      b"AMBIGUOUS_PI 2\n", READ.rstrip(), b"USE 2 0 0 0 0 0 0 0 0 0\n"):
            with self.assertRaises(ValueError):
                project(BytesIO(trace), BytesIO(), "c1", 10)

    def test_no_dma(self):
        out = BytesIO()
        result = project(BytesIO(LABEL + WRITE + READY + b"END\n"), out, "mx29l1100", 10)
        self.assertEqual(out.getvalue(), b"END\n")
        self.assertEqual(result["cpu"], 2)
        self.assertEqual(result["dma"], 0)


class Declaration(unittest.TestCase):
    def test_round_trip_controls(self):
        import json
        from tools.commercial_sweep import encoded
        from tools.flash_panel.__main__ import LOGS, WWF
        raw = encoded(LOGS)
        self.assertEqual(json.loads(raw)[WWF]["20000000"],
                         "3d2325e037b8d3632deb2439075be0edf047c4cb2742c3dd3538c346a9d14cb4")
        self.assertEqual(encoded(json.loads(raw)), raw)

    def test_parse_both_horizons_and_recheck(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from tools.capacity_review.test_capacity_review import inventory, synthetic
        from tools.flash_panel.__main__ import CONTROL, FULL, MODES, inspect
        with TemporaryDirectory() as temp:
            root = Path(temp)
            games, _ = inventory(root)
            game = games["game1"]
            for mode in MODES:
                previous = None
                for budget in (CONTROL, FULL):
                    folder = root / f"{mode}.{budget}"
                    folder.mkdir()
                    prefix = b"" if mode == "c1" else LABEL
                    raw = prefix + WRITE + synthetic(budget, 4)
                    (folder / "stdout").write_bytes(raw)
                    result = inspect(folder, mode, budget, game, previous, True)
                    self.assertEqual(result[2]["metrics"]["vi"], 2)
                    self.assertEqual(result, inspect(folder, mode, budget, game, previous, False))
                    if previous:
                        (folder / "stdout").write_bytes(raw.replace(WRITE, READ))
                        with self.assertRaisesRegex(ValueError, "event prefix mismatch"):
                            inspect(folder, mode, budget, game, previous, False)
                    previous = result[:2]


class ReviewGuards(unittest.TestCase):
    def test_dma_coverage(self):
        def witness(start, end):
            row = DMA.replace(b" 0 7 ", f" {start} 7 ".encode()).replace(b" 8 0 1", f" {end} 0 1".encode())
            return compare_transactions(BytesIO(row), BytesIO(row.replace(b" 1\n", b" 3\n")))
        self.assertEqual(witness(8388600, 8388608)["values"], [[0, 1], [0, 3]])
        for start, end in ((2, 8), (6, 8), (8388608, 8388616), (8388600, 0), (0, 16)):
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                witness(start, end)

    def test_intervals(self):
        from tools.flash_panel.__main__ import interval_end, review

        def stamp(second):
            return f"2026-01-01T00:00:{second:02d}+00:00"

        def arm(start, end, floor):
            return interval_end(dict(start=stamp(start), end=stamp(end)), floor)

        freeze = review.timestamp(stamp(1))
        synthetic = arm(2, 4, freeze)
        short = max(arm(4, 9, synthetic), arm(5, 8, synthetic))
        self.assertEqual(arm(9, 12, short), review.timestamp(stamp(12)))
        for start, end, floor in ((0, 2, freeze), (3, 6, synthetic), (8, 12, short), (9, 9, short)):
            with self.subTest(start=start), self.assertRaises(ValueError):
                arm(start, end, floor)

    def test_frozen_dependencies(self):
        from tools.flash_panel.__main__ import tool_hashes
        hashes = tool_hashes()
        for name in ("replay_core", "audit_proofs"):
            self.assertIn(f"tools/verify_cleanroom/{name}.py", hashes)
