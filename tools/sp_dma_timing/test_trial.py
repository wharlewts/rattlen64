"""Negative controls for the isolated SP model and differential reducer."""
import tempfile
import unittest
from pathlib import Path

import compare
import stage


class Staging(unittest.TestCase):
    def test_never_writes_repository(self):
        with self.assertRaises(ValueError):
            stage.stage(stage.ROOT / "tools" / "unsafe-staging", ["off"])

    def test_changed_input_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "copy"
            for text in ("unknown", "hook hook"):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    stage.edit(path, [("hook", "replacement")])
                self.assertEqual(path.read_text(), text)

    def test_stages_separate_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            scratch = Path(folder) / "source"
            stage.stage(scratch, ["off", "mmio", "deferred"])
            original = stage.ROOT / "crates/n64/src/mem.rt"
            self.assertEqual(original.read_bytes(), (scratch / "crates/n64/src/mem.rt").read_bytes())
            instrumented = scratch / "tools/experiment_n64/src/mem.rt"
            self.assertEqual(instrumented.read_text().count("sp_timing::submit"), 2)
            for mode, (reads, queued) in stage.MODES.items():
                text = (scratch / f"tools/{mode}/src/main.rt").read_text()
                for field, flag in (("timed_reads", reads), ("deferred", queued)):
                    self.assertIn(f"{field} = config.pipeline_timing && {str(flag).lower()}", text)
            with self.assertRaises(FileExistsError):
                stage.stage(scratch, ["off"])


class Compare(unittest.TestCase):
    def setUp(self):
        self.ref = [dict(seq=i + 1, id=3200 + i // 9, index=i % 9,
                         name="dummy::polls_count" if i % 9 == 2 else "control",
                         nonce="old", failed=False, aux=1, detail=8) for i in range(108)]
        self.rows = [dict(r, nonce="new") for r in self.ref]

    def test_timing_only(self):
        self.rows[2].update(aux=3, detail=55)
        self.assertEqual(compare.compared(self.rows, self.ref, "new", True)[0], (3, 55))
        with self.assertRaises(ValueError):
            compare.compared(self.rows, self.ref, "new", False)

    def test_corruption_rejected(self):
        for index, change in ((0, {"failed": True}), (1, {"detail": 0}), (2, {"aux": 0}),
                              (3, {"nonce": "old"}), (7, {"seq": 0}), (8, {"id": 3333})):
            rows = self.rows.copy()
            rows[index] = dict(rows[index], **change)
            with self.subTest(index=index), self.assertRaises(ValueError):
                compare.compared(rows, self.ref, "new", True)
        with self.assertRaises(ValueError):
            compare.compared(self.rows[:-1], self.ref, "new", True)

    def test_all_replicates_count(self):
        row = {"x_polls": 2, "x_count": 40}
        for i in (1, 2, 3):
            row[f"{i}_polls"] = str(i)
            row[f"{i}_count"] = str(38 + i)
        self.assertEqual(compare.score([row], "x"), [3, 1, 1, 1, "0.667", "0.667", 1])


if __name__ == "__main__":
    unittest.main()
