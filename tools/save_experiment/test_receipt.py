"""Fail-closed projection tests with synthetic inputs and no guest code."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.save_experiment.receipt import extract
from tools.save_experiment.replay import LABEL


class Receipt(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "mx29l1100.1"
        self.c1 = self.path.with_name(self.path.name + ".c1")
        self.base = (b"C1 1 1 4 0 63\n" +
                     b"".join(f"MI {i} 0 0 0\n".encode() for i in range(6)) +
                     b"".join(f"IP {i} 0\n".encode() for i in range(8)) +
                     b"END 1" + b" 0" * 21 + b"\n")
        self.c1.write_bytes(self.base)

    def test_valid_selector(self):
        self.path.write_bytes(LABEL + self.base)
        row, item = extract(self.path, "mx29l1100", 1)
        self.assertEqual(row["cycles"], 1)
        self.assertNotEqual(item["raw"], item["projection"])

    def test_bad_projection(self):
        for data in (self.base, LABEL + LABEL + self.base,
                     LABEL + b"AMBIGUOUS_PI 1\n" + self.base,
                     LABEL + self.base.replace(b"END 1", b"END 2")):
            self.path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "invalid projection"):
                extract(self.path, "mx29l1100", 1)
