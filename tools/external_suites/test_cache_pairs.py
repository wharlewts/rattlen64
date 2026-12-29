"""Host controls for paired comparison of complete run inventories."""
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

import cache_pairs as pairs


class CachePairs(unittest.TestCase):
    def test_coverage_and_order(self):
        a, b = dict(id="a"), dict(id="b")
        self.assertEqual(pairs.paired_rows([b, a], [a, b], "id"), [(a, a), (b, b)])
        for bad in ([a], [a, a], [a, b, b], [a, dict(id="c")]):
            with self.assertRaises(ValueError):
                pairs.paired_rows(bad, [a, b], "id")

    def test_rejects_mixed_domains(self):
        meta = dict(domain="I_boot", reset="cold IPL3", memory_bytes=8 << 20, controllers="none",
                    timing="UNPINNED")
        self.assertTrue(pairs.cold_boot(meta))
        for key, value in (("domain", "I_synthetic"), ("reset", "warm"), ("memory_bytes", 4 << 20),
                           ("controllers", "P1"), ("timing", "unknown")):
            self.assertFalse(pairs.cold_boot(dict(meta, **{key: value})))

    def test_external_identity_and_hashes(self):
        ref = dict(id="test", check="framebuffer_text_rows", sha256="a"*64, png_sha256="",
                   default_limit="123", default_status="FAIL")
        row = dict(id="test", rom_sha256="a"*64, step_budget=123, status="FAIL",
                   stdout_sha256="b"*64, frame_sha256="c"*64)
        report = dict(pipeline=False, strict_timing=False, results=[row],
                      inventory_sha256=pairs.matrix.digest(pairs.DOCS / "external.csv"))
        with patch.object(pairs, "inventory", return_value=[ref]):
            self.assertEqual(pairs.external(report, "default")["I_synthetic"][0][3], "FAIL")
            for change in (dict(frame_sha256=""), dict(stdout_sha256="z"*64), dict(step_budget=124),
                           dict(rom_sha256="d"*64), dict(status="PASS")):
                with self.assertRaises(ValueError):
                    pairs.external(dict(report, results=[dict(row, **change)]), "default")

    def test_fails_before_output_on_digest_drift(self):
        first = ("manifest", {("file", "mode", "I_boot"): [("a", "input", 4, "FAIL", "digest", "")]})
        second = ("manifest", {("file", "mode", "I_boot"): [("a", "input", 4, "FAIL", "other", "")]})
        output = StringIO()
        with patch.object(pairs, "collect", side_effect=[first, second]), self.assertRaises(ValueError):
            pairs.compare(Path("before"), Path("after"), output)
        self.assertEqual(output.getvalue(), "")
