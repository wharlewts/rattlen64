"""Regression tests for the model-only RDRAM service calculation."""
import io
import unittest
from pathlib import Path

from critical_service import PERIOD, charges, check

REPORT = (Path(__file__).resolve().parents[2]/'docs/validation/critical-pair-service.csv').read_text()


class ServiceTests(unittest.TestCase):
    def test_phases(self):
        for phase in range(PERIOD):
            self.assertEqual(charges(phase, 1), int(1420 <= phase < 1460))
            self.assertEqual(charges(phase, 75), 2)
        for start in (-1, PERIOD):
            with self.assertRaises(ValueError):
                charges(start, 1)

    def test_captured(self):
        self.assertEqual(check(io.StringIO(REPORT)), {'checked': 48, 'differences': []})
        bad = REPORT.replace('103652', '103592', 1)
        self.assertEqual(len(check(io.StringIO(bad))['differences']), 1)

    def test_bad_input(self):
        rows = REPORT.splitlines(True)
        for wrong in (rows[:-1], rows + rows[1:2], [rows[0], rows[1].replace(',836,', ',1500,')] + rows[2:]):
            with self.assertRaises(ValueError):
                check(io.StringIO(''.join(wrong)))
