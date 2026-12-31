"""Exercise the fixed oracle without ROMs or a Rattle compiler."""
from pathlib import Path
import tempfile
import unittest

from tools.save_experiment.controls import FREEZE, digest, expected, verify
from tools.save_experiment.stage import stage


class Controls(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.out = Path(scratch.name)
        self.files = expected()
        for name, data in self.files.items():
            (self.out / name).write_bytes(data)

    def test_fixed_oracle(self):
        self.assertEqual(len(self.files), 85)
        self.assertEqual(digest(self.files), FREEZE)
        self.assertEqual(verify(self.out), FREEZE)

    def test_untouched_bytes_and_edges(self):
        for name, offset in (("sector.flash", -1), ("setup.flash", 3),
                             ("array.ram", 2039), ("id.ram", 583), ("cold.sram", 0),
                             ("first.page", 40), ("fresh.hidden", 80), ("legacy.rom", 127),
                             ("stdout", 2)):
            path = self.out / name
            data = bytearray(self.files[name])
            data[offset] ^= 1
            path.write_bytes(data)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "unexpected"):
                verify(self.out)
            path.write_bytes(self.files[name])

    def test_missing_or_extra_file(self):
        extra = self.out / "extra"
        extra.touch()
        with self.assertRaises(ValueError):
            verify(self.out)
        extra.unlink()
        (self.out / "chip.flash").unlink()
        with self.assertRaises(ValueError):
            verify(self.out)

    def test_isolated_staging(self):
        with self.assertRaises(ValueError):
            stage(Path(__file__).resolve().parent / "unsafe-output")
        with self.assertRaises(FileExistsError):
            stage(self.out)
