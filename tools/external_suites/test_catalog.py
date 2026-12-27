"""Exercise public staging without including any third-party images."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from generate_manifest import build_manifest, check_staged, core_catalog


class CoreCatalog(unittest.TestCase):
    def test_public_core_ids_and_methods(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = core_catalog(root / "absent.json")
            self.assertEqual(len(entries), 125)
            self.assertEqual(len({e["rom"] for e in entries}), 125)
            for row in entries:
                rel = Path(row["rom"])
                self.assertFalse(rel.is_absolute())
                self.assertNotIn("..", rel.parts)
                path = root / "repos" / "PeterLemon-N64" / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(bytes(16))
            manifest = build_manifest(root, root)
            observed = {t["id"]: t["detection"]["mechanism"] for t in manifest["tests"]}
            report = Path(__file__).resolve().parents[2] / "docs/validation/external.csv"
            with report.open(newline="") as stream:
                expected = {r["id"]: r["check"] for r in csv.DictReader(stream)
                            if r["id"].startswith("peterlemon/")}
            self.assertEqual(observed, expected)
            self.assertEqual(manifest["summary"]["peterlemon_disk_inventory"]["missing_core_roms"], [])

    def test_local_catalog_with_missing_rom(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            override = root / "tests" / "peterlemon_catalog.json"
            override.parent.mkdir()
            override.write_text(json.dumps({"tests": [{"rom": "missing.N64"}]}))
            inventory = build_manifest(root, root)["summary"]["peterlemon_disk_inventory"]
            self.assertEqual(inventory["missing_core_roms"], ["missing.N64"])
            self.assertEqual(inventory["demos_and_other_roms"], 0)

    def test_both_budgets_and_missing_suite(self):
        tests = [dict(id="probe", sha256="abc", detection=dict(mechanism="text"),
                      default_cycles=42, pipeline_cycles=99)]
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "inventory.csv"
            header = "id,sha256,check,png_sha256,default_limit,pipeline_limit\n"
            csv_path.write_text(header + "probe,abc,text,,42,99\n")
            check_staged(tests, csv_path)
            for altered in ([], [dict(tests[0], default_cycles=43)],
                            [dict(tests[0], pipeline_cycles=100)]):
                with self.assertRaises(ValueError):
                    check_staged(altered, csv_path)
