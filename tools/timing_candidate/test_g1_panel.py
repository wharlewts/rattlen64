"""Proof overlay reversibility and directed-panel controls. No proof jobs here."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import patch
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

import g1_panel as panel
import g1_receipt
from check_evidence import HERE, ROOT


def executable(tree):
    # No nested braces in the Rattle clauses added by this overlay.
    return {p.relative_to(tree): re.sub(r"\s+", " ", re.sub(
        r"\b(?:ensures|ghost)\s*\{[^{}]*\};?", "", p.read_text()))
        for p in tree.glob("*/src/**/*.rt")}


def clauses(tree):
    return Counter((p.relative_to(tree), clause) for p in tree.glob("*/src/**/*.rt")
                   for clause in re.findall(r"\b(?:ensures|requires)\s*\{[^{}]*\}", p.read_text()))


def unbound(manifest):
    for key in ("base-n64", "base-history"):
        yield dict(id=key, verdict="survived", own=dict(seconds=1, rc=0, goals=[], errors=[]))
    for edit in manifest["mutants"]:
        name = Path(edit["file"]).stem + "-" + edit["function"]
        yield dict(id=edit["id"], verdict="killed", own=dict(seconds=1, rc=101, goals=[name + "-returns"],
            errors=[f"error: `{name}` has goals that its tactic doesn't prove",
                    "error: the theorem of `rattlen64_n64` failed, so nothing is proved"]))


def fixtures(manifest):
    digest = sha256(json.dumps(manifest).encode()).hexdigest()
    for row in unbound(manifest):
        yield dict(row, binding=panel.mutate.binding(manifest, digest, row["id"]))


class TimingPanelTests(unittest.TestCase):
    def prepare(self, root, patches):
        tree = root / "crates"
        shutil.copytree(ROOT / "crates", tree, ignore=shutil.ignore_patterns("target"))

        def apply(name, *flags):
            subprocess.run(["git", "apply", "--no-index", "--include=crates/*",
                            *flags, HERE / (name + ".patch")], cwd=root, check=True)

        for name in patches:
            apply(name)
        original = panel.historical(tree)
        self.assertEqual(len(original["mutants"]), 11)
        code = executable(tree)
        old = clauses(tree)
        apply("timing-contracts")
        self.assertEqual(code, executable(tree))
        self.assertFalse(old - clauses(tree))
        manifest = panel.plan(tree)
        self.assertEqual(panel.fingerprint(manifest["mutants"][:11]),
                         panel.fingerprint(original["mutants"]))
        self.assertEqual(len(manifest["mutants"]), 13)
        apply("timing-contracts", "-R")
        self.assertEqual(panel.historical(tree), original)
        return manifest

    def test_all_variants(self):
        digests = set()
        for patches in (["tandem"], ["tandem", "lane"], ["tandem", "drain"],
                        ["tandem", "drain", "lane"]):
            with self.subTest(patches=patches), tempfile.TemporaryDirectory() as tmp:
                manifest = self.prepare(Path(tmp), patches)
                digests.add(manifest["crates_sha256"])
        self.assertEqual(len(digests), 4)

    def test_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tree = root / "crates"
            manifest = self.prepare(root, ["tandem"])
            subprocess.run(["git", "apply", "--no-index", HERE / "timing-contracts.patch"],
                           cwd=root, check=True)
            plan = json.dumps(manifest).encode()
            rows = list(fixtures(manifest))
            raw = "\n".join(map(json.dumps, rows)).encode()
            run = root / "positive"
            with self.assertRaises(ValueError):
                g1_receipt.verify("overlap", tree, run)
            result = g1_receipt.capture("overlap", tree, plan, raw, run)
            self.assertEqual(result["killed"], 13)
            self.assertEqual(result["unresolved"], {})
            with self.assertRaises(FileExistsError):
                g1_receipt.capture("overlap", tree, plan, raw, run)
            for key in ("plan.json", "results.jsonl", "receipt.json"):
                path = run / "overlap" / key
                data = path.read_bytes()
                if key == "receipt.json":
                    path.write_text(json.dumps(dict(result, variant="wait")))
                else:
                    path.write_bytes(data + b" ")
                with self.assertRaises(ValueError):
                    g1_receipt.verify("overlap", tree, run)
                path.write_bytes(data)
            rows[2].update(verdict="survived", own=rows[0]["own"])
            rows[3].update(verdict="timeout", own=dict(rc=None, seconds=900, errors=["timeout"]))
            rows[4].update(verdict="invalid", own=dict(rc=1, seconds=1, errors=["error"], goals=[]))
            raw = "\n".join(map(json.dumps, rows)).encode()
            result = g1_receipt.capture("overlap", tree, plan, raw, root / "negative")
            self.assertEqual(result["killed"], 10)
            self.assertEqual(result["unresolved"], {"timing-01": "survived",
                             "timing-02": "timeout", "timing-03": "invalid"})
            (tree / "n64/src/lib.rt").write_text("// changed")
            with self.assertRaises(ValueError):
                g1_receipt.verify("overlap", tree, run)

    def test_bound_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tree = root / "crates"
            manifest = self.prepare(root, ["tandem"])
            subprocess.run(["git", "apply", "--no-index", HERE / "timing-contracts.patch"],
                           cwd=root, check=True)
            args = SimpleNamespace(crates=tree, mutants=root / "plan", out=root / "results",
                                   workers=1, timeout=900, scratch=root)
            raw = json.dumps(manifest).encode()
            args.mutants.write_bytes(raw)
            expected = list(fixtures(manifest))
            with patch.object(panel.mutate, "prove", side_effect=[r["own"] for r in expected]) as prove:
                panel.mutate.run(args)
                panel.mutate.run(args)
                self.assertEqual(prove.call_count, 15)
            actual = list(map(json.loads, args.out.read_text().splitlines()))
            self.assertEqual(actual, expected)
            panel.check(manifest, raw, map(json.dumps, actual))
            args.mutants.write_bytes(raw + b" ")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.mutate.run(args)
            args.mutants.write_bytes(raw)
            subprocess.run(["git", "apply", "--no-index", "-R", HERE / "timing-contracts.patch"],
                           cwd=root, check=True)
            for name in ("drain", "timing-contracts"):
                subprocess.run(["git", "apply", "--no-index", HERE / (name + ".patch")],
                               cwd=root, check=True)
            other = panel.plan(tree)
            foreign = list(fixtures(other))
            relabeled = deepcopy(foreign)
            relabeled[8]["id"], relabeled[9]["id"] = relabeled[9]["id"], relabeled[8]["id"]
            raw = json.dumps(other).encode()
            args.mutants.write_bytes(raw)
            for invalid in (actual[::-1], foreign[:8] + actual[8:9] + foreign[9:],
                            actual[:1] + foreign[1:], relabeled, list(unbound(other))):
                lines = list(map(json.dumps, invalid))
                args.out.write_text("\n".join(lines) + "\n")
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.mutate.run(args)
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.check(other, raw, lines)
                with self.assertRaisesRegex(ValueError, "identity"):
                    g1_receipt.inspect_results(other, lines, sha256(raw).hexdigest())

    def test_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self.prepare(Path(tmp), ["tandem"])
        rows = list(fixtures(manifest))
        panel.check(manifest, json.dumps(manifest).encode(), map(json.dumps, rows))
        for index, field, value in ((0, "rc", 101), (1, "errors", ["error"]),
                                    (2, "goals", ["other-returns"]), (3, "rc", None),
                                    (4, "errors", ["error: wrong target"]),
                                    (5, "rc", 0), (6, "rc", False),
                                    (7, "seconds", -1), (8, "seconds", float("nan"))):
            altered = deepcopy(rows)
            altered[index]["own"][field] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                panel.check(manifest, json.dumps(manifest).encode(), map(json.dumps, altered))
        for altered in (rows[1:], rows[:-1], rows + [rows[0]], rows[:-1] + [rows[2]]):
            with self.assertRaises(ValueError):
                panel.check(manifest, json.dumps(manifest).encode(), map(json.dumps, altered))
        for extra in ("error: unrelated failure", "error: timeout"):
            altered = deepcopy(rows)
            altered[2]["own"]["errors"].insert(0, extra)
            with self.assertRaises(ValueError):
                panel.check(manifest, json.dumps(manifest).encode(), map(json.dumps, altered))
        forged = deepcopy(manifest)
        forged["mutants"][0]["line"] += 1
        for altered in (forged, dict(manifest, crates_sha256="0"*64)):
            with self.assertRaises(ValueError):
                panel.check(manifest, json.dumps(altered).encode(), map(json.dumps, rows))
        with self.assertRaises(ValueError):
            panel.check(manifest, json.dumps(manifest).encode(), ['{"id":1,"id":2}'])
