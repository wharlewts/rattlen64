"""Offline checks for the two frozen RDP/VI plans, independent of proof results."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import mutate
import new_holdout as panel


def plans():
    return [json.loads((mutate.HERE / name).read_bytes())
            for name in (panel.BEFORE_FILE, panel.AFTER_FILE)]


class NewHoldout(unittest.TestCase):
    def test_pinned_files_and_relocation(self):
        before, after = plans()
        self.assertEqual(before["crates_sha256"], panel.BEFORE)
        self.assertEqual(after["crates_sha256"], panel.AFTER)
        for name, want in (
            (panel.BEFORE_FILE, "daa617a46c05b485037a85ace6a34157f3c46ea440ddcd200fab7da43e4e21af"),
            (panel.AFTER_FILE, "1000f9bfab8757e3b6f8c3a0557442a70b0f1237dd20f14625d38d9d5ed2239d"),
        ):
            data = (mutate.HERE / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), want)
            self.assertEqual(panel.encode(json.loads(data)).encode(), data)
        for a, b in zip(before["mutants"], after["mutants"], strict=True):
            self.assertEqual(a | {"line": b["line"]}, b)
            self.assertGreater(b["line"], a["line"])

    def test_operator_and_statement_counts(self):
        expected = {
            "exec_command": (7, 7), "step_one_cmd": (12, 12), "new": (6, 5),
            "write_dpc_status": (30, 15), "step_vi": (8, 8), "vi_next_field": (5, 5),
            "vi_cycles_per_halfline": (1, 1), "coverage_byte": (2, 2),
        }
        for plan in plans():
            rows = plan["mutants"]
            self.assertEqual([r["id"] for r in rows], [f"new-{i:03d}" for i in range(1, 72)])
            self.assertEqual(len({(*panel.statement(r), r["after"]) for r in rows}), 71)
            self.assertEqual(len({(r["file"], r["line"]) for r in rows}), 55)
            sites = Counter(map(panel.statement, rows))
            self.assertEqual(Counter(sites.values()), {1: 48, 2: 1, 3: 3, 4: 3})
            by_name = Counter(r["function"] for r in rows)
            site_counts = Counter(fn for _, fn, _ in sites)
            self.assertEqual({n: (k, site_counts[n]) for n, k in by_name.items()}, expected)
            for r in rows:
                self.assertNotEqual(r["before"], r["after"])
                self.assertIn(r["function"], panel.TARGETS[r["file"]])
                self.assertEqual(r["crate"], r["file"].split("/")[0])
                self.assertIs(r["annotated"], True)

    def test_prior_lines_excluded_across_relocations(self):
        prior = panel.prior_statements()
        self.assertEqual(len(prior), 361)
        self.assertEqual(sum(fn in panel.TARGETS.get(f, ()) for f, fn, _ in prior), 11)
        for plan in plans():
            self.assertFalse(prior.intersection(map(panel.statement, plan["mutants"])))
        # Even stripping whitespace and trailing comments exposes no old line.
        def compact(key):
            f, fn, line = key
            return f, fn, "".join(line.split("//")[0].split())
        excluded = set(map(compact, prior))
        for r in plans()[0]["mutants"]:
            self.assertNotIn(compact(panel.statement(r)), excluded)

    def test_frozen_prior_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in panel.PRIOR:
                (root / name).write_bytes((mutate.HERE / name).read_bytes())
            (root / "hourly-future.json").write_text(panel.encode(plans()[0]))
            self.assertEqual(panel.prior_statements(root), panel.prior_statements())
            path = root / "architecture-before.json"
            path.write_bytes(path.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "prior plans"):
                panel.prior_statements(root)

    def test_refuse_unpinned_sources(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaisesRegex(ValueError, "e811936"):
                panel.write_plans(root, root, root / "out")
            self.assertFalse((root / "out").exists())
