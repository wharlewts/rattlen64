"""Controls using only the spent Wave 9 panel. No fresh draw or proof run."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import holdout_records as holdout

WAVE = holdout.ROOT / "tools/proof_mutation/wave9"
PLAN = WAVE / "ff4a16e.json"
LOG = WAVE / "ff4a16e.jsonl"
REVIEWS = WAVE / "reviewed-eq.json"
PIN = "471654a2263b50eda7e5cb52ea3425265a192b954a238a50aecf1f9044211071"


def stream(rows):
    return b"".join((json.dumps(row) + "\n").encode() for row in rows)


def synthetic_result(key, killed, binding):
    crate = key.split("-")[0]
    errors = [f"error: the theorem of `rattlen64_{crate}` failed, so nothing is proved"]
    passed = dict(rc=0, seconds=1.0, errors=[], goals=[])
    failed = dict(rc=101, seconds=2.0, errors=errors, goals=[])
    row = dict(id=key, own=failed if killed else passed, binding=binding,
               verdict="killed" if killed else "survived")
    if not killed and crate not in ("n64", "history", "base"):
        row["n64"] = passed
    return row


def fixture(test):
    # Reuse the spent edit list. Isolate source files and seed history in synthetic bundles.
    native = json.loads(PLAN.read_bytes())

    def digest(_root, edit=None):
        return (sha256(edit["id"].encode()).hexdigest() if edit else native["crates_sha256"])

    for mock in (patch.object(holdout, "SPENT", ()),
                 patch.object(holdout, "replay", return_value=native),
                 patch.object(holdout.mutate, "digest", side_effect=digest)):
        mock.start()
        test.addCleanup(mock.stop)
    test.raw(holdout.GENERATOR.read_bytes())
    test.raw(holdout.SCANNER.read_bytes())
    test.protocol = holdout.protocol(test.sha, test.sha)
    freeze = test.blob(test.protocol)
    workers = {m["id"]: digest(None, m) for m in native["mutants"]}
    test.panel = dict(native, worker_sha256=workers)
    pin = test.blob(test.panel)
    test.jobs = {key: synthetic_result(key, key in workers and not key.endswith("-E9"),
                                       holdout.mutate.binding(test.panel, pin, key))
                 for key in [*holdout.BASES, *workers]}
    test.holdout_report = dict(plan_sha256=pin, provenance_sha256=freeze, binary_sha256=test.sha,
                               reviewer="test only", results_sha256=test.raw(stream(test.jobs.values())),
                               equivalent_sha256=test.blob({}))
    evidence = test.blob(test.holdout_report)
    for spec, row in zip(test.plan, test.rows):
        if spec["suite"] == "holdout":
            for entry in (spec, row):
                entry.update(input_sha256=pin, provenance_sha256=freeze, oracle="proof-mutation",
                             argv=list(holdout.COMMAND))
            row.update(evidence_sha256=evidence,
                       raw=dict(killed=8, survived=1, invalid=0, equivalent=0, timeout=0))


class Binder(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        self.crates = root / "crates"
        self.plan, self.output = root / "native.json", root / "plan.json"
        for crate in holdout.mutate.CRATES:
            path = self.crates / crate / "src/lib.rt"
            path.parent.mkdir(parents=True)
            path.write_text("".join(f"fn f{i}() -> bool\n    ensures {{ true }}\n{{\n    true\n}}\n"
                                    for i in range(10)))
        self.native = holdout.replay(self.crates, 20261236)
        data = holdout.encoded(self.native)
        self.assertEqual(sha256(data).hexdigest(),
                         "fb4229ee1c799c7458e50e8a043e02de02842f6864ae291f836530c142e4cde2")
        self.plan.write_bytes(data)

    def cli(self, output):
        return subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("bind_holdout.py")),
                               "--crates", str(self.crates), "--plan", str(self.plan), "--out", str(output)],
                              capture_output=True, text=True)

    def test_bind_native(self):
        result = self.cli(self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = self.output.read_bytes()
        self.assertEqual(result.stdout.strip(), sha256(data).hexdigest())
        plan = json.loads(data)
        self.assertEqual(plan["worker_sha256"]["bits-E1"],
                         "c7f9da5b947e377e5dd3b6ac2d1afd6489d31fe0717eeba3ea56ea539730b899")
        self.assertEqual(len(set(plan["worker_sha256"].values())), 108)
        source = self.native["crates_sha256"]
        with self.assertRaisesRegex(ValueError, "spent"):
            holdout.check_plan(plan, source)
        with patch.object(holdout, "SPENT", ()), patch.object(holdout, "CRATES", self.crates):
            holdout.check_plan(plan, source)
            plan["worker_sha256"]["bits-E1"] = source
            with self.assertRaisesRegex(ValueError, "worker sources"):
                holdout.check_plan(plan, source)
        self.assertNotEqual(self.cli(self.output).returncode, 0)
        self.assertEqual(self.output.read_bytes(), data)
        self.assertEqual(json.loads(self.plan.read_bytes()), self.native)

    def test_bind_wrong_source_and_sampler(self):
        self.assertIn("inside source tree", self.cli(self.crates / "bad").stderr)
        changed = self.crates / "extra"
        changed.write_text("changed")
        self.assertIn("wrong holdout source", self.cli(self.output).stderr)
        changed.unlink()
        self.native["mutants"][0]["function"] = "f1"
        self.plan.write_bytes(holdout.encoded(self.native))
        self.assertIn("different generated holdout plan", self.cli(self.output).stderr)
        self.assertFalse(self.output.exists())


class Holdout(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(PLAN.read_bytes())
        self.rows = {r["id"]: r for r in map(json.loads, LOG.read_bytes().splitlines())}
        self.reviews = json.loads(REVIEWS.read_bytes())

    def parse(self):
        return holdout.outcomes(self.plan, PIN, stream(self.rows.values()), self.reviews)

    def test_spent(self):
        self.assertEqual(sha256(PLAN.read_bytes()).hexdigest(), PIN)
        raw, reviewed = holdout.outcomes(self.plan, PIN, LOG.read_bytes(), self.reviews)
        self.assertEqual(Counter(raw.values()), dict(killed=80, survived=23, invalid=5))
        self.assertEqual(Counter(reviewed.values()), dict(killed=80, survived=22, invalid=5, equivalent=1))
        self.assertEqual(holdout.scores(self.plan["mutants"], reviewed)["rsp"],
                         dict(killed=4, survived=4, equivalent=1, invalid=0, timeout=0))
        for seed in (20261228, 20261229, 20261230, 20261231, 20261232, 20261234,
                     20261235, 20261236, 20261237, 20261238, 20261239, True, 20261236.0):
            with self.subTest(seed=seed), self.assertRaisesRegex(ValueError, "spent"):
                holdout.check_plan(dict(self.plan, seed=seed), self.plan["crates_sha256"])

    def test_inventory(self):
        with (patch.object(holdout, "SPENT", ()), patch.object(holdout, "replay", return_value=self.plan),
              patch.object(holdout.mutate, "digest", return_value="other")):
            workers = {m["id"]: "other" for m in self.plan["mutants"]}
            valid = dict(self.plan, worker_sha256=workers)
            holdout.check_plan(valid, self.plan["crates_sha256"])
            with self.assertRaisesRegex(ValueError, "missing holdout worker"):
                holdout.check_plan(self.plan, self.plan["crates_sha256"])
            for change in (dict(count=9.0), dict(count=8), dict(crates_sha256="other"),
                           dict(mutants=self.plan["mutants"][:-1]), dict(worker_sha256={})):
                with self.subTest(change=list(change)), self.assertRaises(ValueError):
                    holdout.check_plan(valid | change, self.plan["crates_sha256"])
            first, *others = self.plan["mutants"]
            for change in (dict(annotated=1), dict(annotated=False), dict(id="bits-N1"), dict(crate="rsp"),
                           dict(id="bits-E2"), dict(after=first["before"]), dict(function="other"),
                           dict(line=float(first["line"])), dict(file="other")):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    plan = dict(valid, mutants=[first | change, *others])
                    holdout.check_plan(plan, self.plan["crates_sha256"])

    def test_results(self):
        base = self.rows["base-n64"]
        for key in ("base-n64", "base-history", "bits-E7"):
            with self.subTest(key=key), patch.dict(self.rows), self.assertRaisesRegex(ValueError, "missing"):
                del self.rows[key]
                self.parse()
        for key in ("base-n64", "base-history"):
            with patch.dict(self.rows[key], synthetic_result(key, True, {})):
                del self.rows[key]["binding"]
                crate = key[5:]
                self.rows[key]["own"]["errors"] = [
                    f"error: the theorem of `rattlen64_{crate}` failed, so nothing is proved"]
                with self.assertRaisesRegex(ValueError, "control"):
                    self.parse()
        for extra in (json.dumps(base), '{"id":"x","id":"y"}', json.dumps(dict(base, id="extra"))):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                holdout.outcomes(self.plan, PIN, LOG.read_bytes() + extra.encode(), {})
        with patch.dict(self.rows["rsp-E7"]), self.assertRaisesRegex(ValueError, "dependent"):
            del self.rows["rsp-E7"]["n64"]
            self.parse()
        for change in (dict(verdict="survived"), dict(n64=base["own"]), dict(extra=True)):
            with patch.dict(self.rows["bits-E1"], change), self.assertRaises(ValueError):
                self.parse()

    def test_unrelated_crate_diagnostic(self):
        for key, job in (("bits-E1", "own"), ("bus-E1", "n64")):
            for label, verdict in (("the theorem of the tests of", "invalid"),
                                   ("the theorem of", "killed"), ("the contracts of", "invalid")):
                error = f"error: {label} `rattlen64_rsp` failed, so nothing is proved"
                failed = dict(rc=101, seconds=1.0, errors=[error], goals=[])
                with self.subTest(key=key, label=label), patch.dict(self.rows[key], {job: failed, "verdict": verdict}):
                    with self.assertRaisesRegex(ValueError, "diagnostic"):
                        self.parse()

    def test_diagnostics(self):
        wrong = "error: the theorem of `rattlen64_rsp` failed, so nothing is proved"
        for change in (dict(rc=False), dict(rc=101.0), dict(rc=1), dict(rc=0),
                       dict(seconds=True), dict(seconds=-1), dict(seconds=float("nan")),
                       dict(seconds=901), dict(errors=[]), dict(errors=[wrong]),
                       dict(errors=[wrong, "error: compiler terminated"]), dict(goals=""),
                       dict(errors="error: incomplete"), dict(goals=[False])):
            with self.subTest(change=change), patch.dict(self.rows["bits-E1"]["own"], change):
                with self.assertRaisesRegex(ValueError, "diagnostic"):
                    self.parse()
        with patch.dict(self.rows["base-history"]["own"], rc=False), self.assertRaises(ValueError):
            self.parse()
        timeout = dict(rc=None, seconds=900, errors=["timeout"])
        with patch.dict(self.rows["bits-E1"], own=timeout, verdict="timeout"), self.assertRaises(ValueError):
            self.parse()

    def test_reviews(self):
        for key, reason in (("unknown", "x"), ("bits-E1", "x"), ("base-history", "x"),
                            ("rsp-E7", True), ("rsp-E7", " \n"), ("rsp-E7", None)):
            with patch.dict(self.reviews, {key: reason}), self.assertRaisesRegex(ValueError, "review"):
                self.parse()
