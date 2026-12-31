"""Guard the seeded replay oracle and its receipt against missing evidence."""

from copy import deepcopy
import json
import unittest

from seeded import HERE, check_cases, logical_tmem
from verify_seeded import ROOT, compare


class SeededTest(unittest.TestCase):
    def test_case_identity(self):
        cases = json.loads((HERE / "upstream-texture.json").read_text())["cases"]
        check_cases(cases)
        swapped = deepcopy(cases)
        swapped[0]["family"], swapped[-1]["family"] = cases[-1]["family"], cases[0]["family"]
        for invalid in (cases[:-1], cases + cases[:1], cases[:-1] + cases[:1], swapped):
            with self.assertRaises(ValueError):
                check_cases(invalid)

    def test_capture_lanes(self):
        raw = bytes.fromhex("11223344aabbccdd") * 512
        self.assertEqual(logical_tmem(raw), bytes.fromhex("44332211ddccbbaa") * 512)
        for invalid in (raw[:-1], raw + b"x"):
            with self.assertRaises(ValueError):
                logical_tmem(invalid)

    def test_receipt_drift(self):
        receipt = json.loads((ROOT / "docs/validation/seeded-replay.json").read_text())
        compare(receipt, deepcopy(receipt))
        for key in ("crates_sha256", "runner_sha256"):
            changed = deepcopy(receipt)
            changed["identity"][key] = "0" * 64
            with self.assertRaises(ValueError):
                compare(changed, receipt)
        for key in ("transfers", "texture", "fill"):
            incomplete = deepcopy(receipt)
            del incomplete[key]
            with self.assertRaises(ValueError):
                compare(incomplete, receipt)
        changed = deepcopy(receipt)
        changed["texture"]["checks"]["sync"]["sync_count"] = True
        with self.assertRaises(ValueError):
            compare(changed, receipt)
