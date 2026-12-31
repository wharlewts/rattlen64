"""No private assets. Exercise observation bounds and executable resolution."""
from pathlib import Path
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.save_experiment import controls, extend, replay, sectors
from tools.save_trace.check import compare

DMA = b"DMA 2 12 1 134217728 16 7 7 0 134217736 24 12 13\n"
USE = b"USE 2 12 0 0 0 0 0 0 0 0\n"
SAVE = b"SAVE 1 8 1 134283264 4 3774873600 0 7\n"


class Review(unittest.TestCase):
    def test_candidate_absent_and_clipped(self):
        self.assertEqual(replay.candidate(b"", b"", 2), ([], [], []))
        self.assertEqual(tuple(map(len, replay.candidate(b"", SAVE, 2))), (1, 0, 0))
        self.assertEqual(tuple(map(len, replay.candidate(b"", DMA + USE, 2))), (0, 1, 1))
        self.assertEqual(replay.window_length(1, 100005), 100001)
        for raw in (b"", SAVE, SAVE + DMA + USE):
            with self.assertRaises(ValueError):
                compare(b"", raw)

    def test_bad_candidate(self):
        for raw in (DMA, USE, DMA + USE, DMA + USE + USE,
                    DMA + USE.replace(b"USE 2", b"USE 3"),
                    SAVE.replace(b"SAVE 1", b"SAVE 4")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                replay.candidate(b"", raw, 3)

    def test_sector_boundaries(self):
        with TemporaryDirectory() as scratch:
            out = Path(scratch)
            files = sectors.expected()
            for name, data in files.items():
                (out / name).write_bytes(data)
            sectors.verify(out)
            for index in (127, 128, 255, 256):
                data = bytearray(files["after.flash"])
                data[index * 128] ^= 1
                (out / "after.flash").write_bytes(data)
                with self.assertRaises(ValueError):
                    sectors.verify(out)

    def test_no_path_search(self):
        with TemporaryDirectory() as scratch:
            out = Path(scratch) / "out"
            for run, args in ((controls.run, (out,)), (sectors.run, (out,)),
                              (replay.run, (None, None, None, out)),
                              (extend.run, (None, None, None, None, out))):
                with self.assertRaises(FileNotFoundError):
                    run(Path("no-such-local-binary"), *args)
                self.assertFalse(out.exists())
            with patch("tools.save_experiment.controls.run_resolved") as invoke:
                relative = Path(os.path.relpath(__file__))
                controls.run(relative, out)
                invoke.assert_called_once_with(Path(__file__).resolve(), out)
