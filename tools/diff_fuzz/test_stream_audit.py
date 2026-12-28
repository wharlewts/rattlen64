"""Host-only tests for stream equality and the independent oracle comparison."""
import unittest
from hashlib import sha256
from pathlib import Path
import tempfile

from stream_audit import audit, compare


class StreamControls(unittest.TestCase):
    def test_hashes_before_splitting_and_keeps_all_disagreements(self):
        data = b"x\n" * 7
        observed = b"b\n" * 7
        reference = b"a\n" * 7
        summary, details = compare(5, "track", ["x"] * 7, data, observed, observed, reference)
        self.assertEqual(summary[:4], (5, "track", 7, 7))
        self.assertEqual(summary[4:], tuple(sha256(s).hexdigest() for s in (data, observed, reference)))
        self.assertEqual(details[-1], (5, "track", 6, "x", "b", "a"))

    def test_equal_line_counts_do_not_hide_a_changed_byte(self):
        with self.assertRaisesRegex(ValueError, "output changed"):
            compare(5, "track", ["x"], b"x\n", b"1\n", b"1\r\n", b"1\n")

    def test_empty_truncated_and_extra_lines(self):
        for output in (b"", b"\n", b"1\n1\n"):
            with self.subTest(output=output), self.assertRaises(ValueError):
                compare(5, "track", ["x"], b"x\n", output, output, b"1\n")

    def test_changed_oracle_stops_before_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, out = (Path(tmp) / name for name in ("a", "b", "out"))
            for root in (a, b):
                root.mkdir()
                (root / "rsp_oracle").write_text(root.name)
            with self.assertRaisesRegex(ValueError, "oracle binaries differ"):
                audit(a, b, out, 1)
            self.assertFalse(out.exists())
