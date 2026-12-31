"""Synthetic negative controls. No ROM, raw trace or runner required."""
from contextlib import chdir
import json
import os
from unittest.mock import patch
import verify
import tempfile
from pathlib import Path
import unittest

import numpy as np

from verify import identity, instrument, provenance, unique
from witness import PAIR, fault, snapshots, stores


def events():
    # Synthetic fragment with a null forward link and two distinct EXL transitions.
    return np.array([
        [11, 8626868, 0x8012182C, 0x146110, 0x803C7620],
        [11, 8626871, 0x80121838, 0x3C7620, 0],
        [30, 8626876, 0x8012184C, 0x11EE0029, 0],
        [31, 8626876, 0x8012184C, 0, 0x803C7620],
        [30, 8626878, 0x80121854, 0x8DEA0010, 0],
        [31, 8626878, 0x80121854, 0, 0],
        [20, 8626878, 0x80121854, 0, 63],
        [21, 8626878, 0x80121854, 0x2000FF02, 8],
        [22, 8626878, 0x80121854, 0x80121854, 0x80000000],
        [23, 8626878, 0x80121854, 4, 0],
        [24, 8626878, 0x80121854, 0, 0],
        [30, 8627054, 0x80111E60, 0x409B6000, 0],
        [21, 8627054, 0x80111E60, 0xFF02, 8],
        [22, 8627054, 0x80111E60, 0x80121854, 0x80111E64],
    ], dtype=np.uint32)


class Lists(unittest.TestCase):
    def test_null_then_status(self):
        self.assertEqual(fault(events(), PAIR["original"])["step"], 8626878)

    def test_bypassed_guest_fault(self):
        for index, value in ((4, 0), (8, 0x80121858), (13, 0x80000000)):
            with self.subTest(index=index):
                rows = events()
                rows[index, 3 if index == 4 else 4] = value
                with self.assertRaises(ValueError):
                    fault(rows, PAIR["original"])

    def test_no_snapshot(self):
        for key in ("original", "assault"):
            with self.assertRaises(ValueError):
                snapshots(key, ["BOOT 8388608 1 63 1", "DONE"])

    def test_partial_and_wide_writes(self):
        rows = np.array([[35, 1, 0, 8, 0], [36, 1, 0, 8, 1], [32, 2, 0, 11, 0],
                         [33, 3, 0, 14, 0], [34, 4, 0, 16, 0], [32, 5, 0, 13, 0]],
                        dtype=np.uint32)
        self.assertEqual(stores(rows, 4, 12, 4), rows[[0, 3]].tolist())

    def test_missing_control_or_changed_source(self):
        cases = dict.fromkeys(("control", "neutral", "original", "assault"))
        record = dict(rows=cases, provenance={"crates_sha256": "a"*64})
        identity(record, record["provenance"])
        with self.assertRaises(ValueError):
            identity(record, {"crates_sha256": "b"*64})
        del cases["neutral"]
        with self.assertRaises(ValueError):
            identity(record, record["provenance"])

    def test_duplicate_key(self):
        with self.assertRaises(ValueError):
            json.loads('{"mode":"default","mode":"default"}', object_pairs_hook=unique)

    def test_prepared_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / "scratch"
            instrument(build)
            main = build / "tools/boot_trace/src/main.rt"
            main.write_text(main.read_text().replace("snapshot(n);", ""))
            with self.assertRaisesRegex(ValueError, "source drift"):
                provenance(main, build, Path(tmp))


    def test_bare_runner_uses_hashed_file(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            root = Path.cwd()
            instrument(root / "build")
            (root / "bin").mkdir()
            for folder, marker in ((root, "local"), (root / "bin", "PATH")):
                runner = folder / "runner"
                runner.write_text(f"#!/bin/sh\necho {marker}\necho DONE\n")
                runner.chmod(0o700)
            paths = {key: ("image", "pad") for key in verify.CASES}
            args = ["verify.py", "runner", "build", "fleet", "roms", "out", "--run"]
            with patch.dict(os.environ, PATH=str(root / "bin")), patch("sys.argv", args), \
                    patch.object(verify, "inputs", return_value=paths), \
                    patch.object(verify, "results", return_value={"rows": paths}):
                verify.main()
            record = json.loads(Path("out/summary.json").read_text())
            self.assertEqual(record["provenance"]["runner_sha256"], verify.digest(root / "runner"))
            self.assertEqual(Path("out/control.log").read_text(), "local\nDONE\n")


if __name__ == "__main__":
    unittest.main()
