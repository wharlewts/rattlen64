"""Negative controls for the optional local upstream-source harness."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import compare_upstream as probe


class UpstreamInputs(unittest.TestCase):
    def test_reject_wrong_file_before_compilation(self):
        files = {"ares/example.cpp": hashlib.sha256(b"source").hexdigest()}
        with tempfile.TemporaryDirectory() as tmp, patch.object(probe, "FILES", files):
            root = Path(tmp)
            source = root / "example.cpp"
            source.write_bytes(b"source")
            self.assertEqual(probe.inputs(root, root), {"ares/example.cpp": "source"})
            source.write_bytes(b"Source")
            with self.assertRaisesRegex(ValueError, "wrong revision"):
                probe.inputs(root, root)

    def test_missing_cen64_handler(self):
        with self.assertRaisesRegex(ValueError, "unexpected CEN64 handler"):
            probe.check_cop2(dict.fromkeys(probe.FILES, ""))

    def test_tag_controls(self):
        from rtl_icache import check

        lines = [
            "TAG 16 80000B60 '1'",
            "TAG 16 80000B40 '0'",
            "TAG 16 80004B40 '0'",
            "TAG 0 80004B40 '0'",
        ]
        self.assertEqual(len(check("\n".join(lines))), 4)
        for change in (lines[:-1], lines + lines[:1], list(reversed(lines))):
            with self.assertRaises(ValueError):
                check("\n".join(change))
        lines[2] = "TAG 16 80004B40 '1'"
        with self.assertRaises(ValueError):
            check("\n".join(lines))
