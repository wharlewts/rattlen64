import tempfile
import unittest
from pathlib import Path

from invariant_preflight import CRATE, check


class InvariantPreflightTests(unittest.TestCase):
    def test_current_n64_invariants(self):
        self.assertEqual(check(CRATE), [])

    def test_failed_wave_obligations(self):
        with tempfile.TemporaryDirectory() as workspace:
            crate = Path(workspace)
            (crate / "src").mkdir()
            (crate / "proofs").mkdir()
            (crate / "src" / "rdp_ops.rt").write_text(
                "fn triangle() {}\n"
                "fn default_fill_rect() {\n"
                "  for x in 0..8 {\n"
                "    for row in 0u32..4 { break; }\n"
                "  }\n"
                "}\n"
            )
            (crate / "proofs" / "Invariants.antt").write_text(
                "from Rattle.rattlen64_n64.crate.given use\n"
                "  rdp_ops-unshaded_triangle-given,\n"
                "  rdp_ops-default_fill_rect-given\n\n"
                "rdp_ops-default_fill_rect = record {\n"
                "  loop-x = λ now. now.x ≤ 8;\n"
                "}\n"
            )
            self.assertEqual(check(crate), [
                "stale generated import rdp_ops-unshaded_triangle-given",
                "rdp_ops-default_fill_rect: missing loop-row invariant",
            ])


if __name__ == "__main__":
    unittest.main()
