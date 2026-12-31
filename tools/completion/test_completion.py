"""Synthetic controls only. Never write these fixtures to release evidence."""
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import check


class Completion(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        objects = self.root / "objects"
        objects.mkdir()
        self.sha = sha256(b"test only").hexdigest()
        (objects / self.sha).write_bytes(b"test only")
        self.plan = []
        self.rows = []
        # Scale only high-volume suites down for repeated negative controls.
        small = {k: min(n, 1) for k, n in check.FLOORS.items()}
        small["C1", "commercial", "default"] = 317
        small["G1", "timing-mutations", "proof"] = 13
        reduced = patch.object(check, "FLOORS", small)
        reduced.start()
        self.addCleanup(reduced.stop)
        for (gate, suite, mode), count in small.items():
            if suite != "theorem":
                for i in range(count):
                    self.add(gate, suite, mode, str(i))
        for name in ("M2", "M3", "M4", "M5"):
            self.add("P2", "theorem", "proof", name)
        for name in check.CRATES:
            self.add("P1", "holdout", "proof", name)

    def add(self, gate, suite, mode, case):
        key = dict(gate=gate, suite=suite, mode=mode, case=case, oracle="synthetic",
                   input_sha256=self.sha, binary_sha256=self.sha)
        ids = [k for k, v in check.REQUIRED.items() if v == gate]
        self.plan.append(dict(key, requirements=ids))
        if suite == "commercial":
            self.plan[-1]["stimulus"] = "stream" if int(case) < 62 else "attract"
        self.rows.append(dict(key, evidence_sha256=self.sha, crates_sha256=self.sha, status="pass",
                              vi=101, sp=1, rdp=1, stall=False, exception0=1000000,
                              polls=1, samples=1, distinct_frames=2,
                              killed=8, survived=1, equivalent=0, invalid=0, timeout=0))

        if gate in {"R1", "R2"}:
            self.plan[-1]["outputs"] = dict(rdram=self.sha, tmem=self.sha)
            self.rows[-1]["outputs"] = dict(self.plan[-1]["outputs"])
        if gate == "T1":
            self.plan[-1].update(minimum=10, maximum=12)
            self.rows[-1]["observed"] = 12
        if suite == "restore":
            self.plan[-1]["checkpoints"] = ["a"]
            state = dict(cycle=100, polls=2, cursor=1, state_sha256=self.sha,
                         memory_sha256=self.sha, frame_sha256=self.sha)
            self.rows[-1]["continuations"] = {k: {"a": dict(state)}
                                              for k in ("cold1", "cold2", "restored")}

    def run_check(self, pin=None):
        data = json.dumps(dict(crates_sha256=self.sha, cases=self.plan)).encode()
        (self.root / "plan.json").write_bytes(data)
        actual = sha256(data).hexdigest()
        report = dict(crates_sha256=self.sha, plan_sha256=actual, cases=self.rows)
        (self.root / "results.json").write_text(json.dumps(report))
        return check.check_bundle(self.root, pin or actual, self.sha)

    def test_complete_join_and_pin(self):
        self.assertEqual(self.run_check(), len(self.rows))
        with self.assertRaisesRegex(ValueError, "digest"):
            self.run_check("0" * 64)

    def test_live_requirements(self):
        tree = check.ROOT / "_bmad-output/initiative-rattlen64-full-completion/tickets"
        files = [p for p in tree.glob("*/tickets/story-*.md")
                 if not p.stem.endswith(("-result", "-plan"))]
        ids = [req for p in files for req in re.findall(r"^- \*\*(E\d+-REQ-\d+)", p.read_text(), re.M)]
        self.assertEqual(len(files), 27)
        self.assertEqual(len(ids), 81)
        self.assertCountEqual(ids, check.REQUIRED.keys())
        self.assertEqual(set(check.REQUIRED.values()), set("R1 R2 C1 T1 P1 P2 G1 G2 G3 D1".split()))

    def test_missing_duplicate_and_relabel(self):
        original = self.rows.pop()
        with self.assertRaisesRegex(ValueError, "missing"):
            self.run_check()
        self.rows.append(self.rows[0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_check()
        self.rows[-1] = dict(original, oracle="alternate")
        with self.assertRaisesRegex(ValueError, "relabeled"):
            self.run_check()

    def test_stale_or_unresolved(self):
        for field, values in (("status", ["fail", "blocked", "skipped", "pending", "unrun", True]),
                              ("binary_sha256", ["0"*64]), ("crates_sha256", ["0"*64]),
                              ("input_sha256", ["0"*64]), ("evidence_sha256", ["../log", "0"*64])):
            for value in values:
                with self.subTest(field=field, value=value), patch.dict(self.rows[0], {field:value}):
                    with self.assertRaises(ValueError):
                        self.run_check()
        (self.root / "objects" / self.sha).write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "altered"):
            self.run_check()

    def test_failed_measurement_despite_pass_label(self):
        for suite, changes in (("commercial", [{"stall":0}, {"vi":100}, {"rdp":0}, {"sp":True}, {"polls":0},
                                                {"exception0":1000001}]),
                               ("playback", [{"polls":0}, {"samples":1.0}, {"distinct_frames":1}]),
                               ("holdout", [{"timeout":1, "survived":0}, {"killed":"8"}])):
            row = next(r for r in self.rows if r["suite"] == suite)
            for change in changes:
                with self.subTest(change=change), patch.dict(row, change), self.assertRaises(ValueError):
                    self.run_check()

    def test_holdout_rate_and_crate_floor(self):
        rows = {r["case"]: r for r in self.rows if r["suite"] == "holdout"}
        for row in rows.values():
            row.update(killed=7, survived=2)
        with self.assertRaisesRegex(ValueError, "85%"):
            self.run_check()
        rows["rsp"].update(killed=6, survived=3)
        with self.assertRaisesRegex(ValueError, "crate floor"):
            self.run_check()

    def test_shortened_inventory(self):
        for suite in ("timing-mutations", "cold", "theorem", "commercial"):
            i = next(i for i,r in enumerate(self.plan) if r["suite"] == suite)
            spec, row = self.plan.pop(i), self.rows.pop(i)
            with self.subTest(suite=suite), self.assertRaises(ValueError):
                self.run_check()
            self.plan.insert(i, spec)
            self.rows.insert(i, row)

    def test_duplicate_json_key(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            json.loads('{"status":"failed","status":"pass"}', object_pairs_hook=check.unique)

    def test_paired_ids_and_requirement_coverage(self):
        i = next(i for i, r in enumerate(self.plan) if r["suite"] == "platform")
        with patch.dict(self.plan[i], case="other"), patch.dict(self.rows[i], case="other"):
            with self.assertRaisesRegex(ValueError, "unpaired"):
                self.run_check()
        for spec in self.plan:
            if "E01-REQ-01" in spec["requirements"]:
                spec["requirements"].remove("E01-REQ-01")
        with self.assertRaisesRegex(ValueError, "uncovered"):
            self.run_check()

    def test_timing_edit_denominator(self):
        rows = [dict(file="mem", line=i, before="x", after="y") for i in range(13)]
        with patch.object(check, "check_wave4_replays", lambda inspect: inspect("wait", None)), \
                patch.object(check, "timing_plan", return_value={"mutants": rows}):
            self.assertFalse(check.timing_gaps())
            rows[-1] = rows[0]
            self.assertTrue(check.timing_gaps())
            del rows[-2:]
            self.assertIn("11 distinct", check.timing_gaps()[0])

    def test_pixel_and_timing_mismatch(self):
        for suite, bad in (("expanded", {"outputs": {"rdram":self.sha}}),
                           ("transfer", {"outputs": {"rdram":self.sha, "tmem":"0"*64}}),
                           ("cp1", {"observed":13}), ("cpu", {"observed":9})):
            row = next(r for r in self.rows if r["suite"] == suite)
            with self.subTest(suite=suite), patch.dict(row, bad), self.assertRaises(ValueError):
                self.run_check()

    def test_checkpoint_identity(self):
        runs = next(r["continuations"] for r in self.rows if r["suite"] == "restore")
        for bad in ({"cycle":101}, {"frame_sha256":"0"*64}, {"cursor":True}):
            with patch.dict(runs["restored"]["a"], bad), self.assertRaises(ValueError):
                self.run_check()
        runs["cold2"].clear()
        with self.assertRaisesRegex(ValueError, "checkpoint inventory"):
            self.run_check()
