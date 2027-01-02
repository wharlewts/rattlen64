"""Synthetic controls only. Never write these fixtures to release evidence."""
from contextlib import ExitStack
from hashlib import sha256
import json
import fcntl
from functools import lru_cache
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import struct
import unittest
import zlib
from unittest.mock import patch

import check
import inventories
import receipts
import platform_records
import pi_records as pi
import test_pi
import test_pipeline
import test_holdout
from inventories import sweep


@lru_cache
def controls():
    return receipts.controls()


def hygiene():
    return dict(passed=True, total_fns=len(check.CRATES),
                crates={name: dict(fn_count=1) for name in check.CRATES})


def audit(spec):
    entry = dict(mutant_id=spec.mutant_id, crate=spec.crate, file=spec.rel_path,
                 function=spec.function, description=spec.description,
                 invariant_class=spec.invariant_class, killed=True, exit_code=101, wall_sec=1.0,
                 verdict="KILLED_BY_PROVER (rc=101)",
                 refusal_excerpt=[f"error: `{spec.function}` has goals that its tactic doesn't prove"])
    n = len(check.CRATES)
    job = dict(passed=True, exit_code=0)
    summary = dict(mutations_skipped=False, overall_passed=True, requested_checks_passed=True,
                   total_cleanroom_prove_sec=float(n), total_mutation_sec=1.0,
                   crates_proved=n, crates_audited=n, total_proved_fns=n, hygiene_violations=0,
                   mutants_killed=1, mutants_total=1, kit_check_passed=True, antt_core_passed=True)
    proof = dict(all_passed=True, crates_total=n, crates_passed=n, total_proved_fns=n,
                 total_cleanroom_prove_sec=float(n), crates={
                     name: dict(job, proved_fns=1, wall_sec=1.0, rattle_steps=1) for name in check.CRATES})
    return dict(summary=summary, hygiene=hygiene(), cleanroom_prove=proof,
                kit_check=job, antt_core=dict(job, kernels=["new", "proved"]),
                mutations=dict(mutants_killed=1, mutants_total=1, all_killed=True,
                               ledger=[entry], total_mutation_sec=1.0))


def platform_log(nonce, records, pipeline, silent):
    def block(tag, rows):
        n = len(rows)
        payload = struct.pack(">3IQ7I", 0x4e363450, 1, 56 + 40*n, nonce, 0,
                              8388608, n, 0, n+1, int(tag == b"N64C"), 0)
        payload += b"".join(struct.pack(">8IQ", *r, nonce) for r in rows) + b"END!"
        payload += struct.pack(">I", zlib.crc32(payload))
        return b"".join(tag + b" " + payload[i:i+32].hex().encode() + b"\n"
                        for i in range(0, len(payload), 32))

    prefix = b"RATTLEN64_PIPELINE enabled\n" if pipeline else b""
    checkpoint = b"" if silent else block(b"N64C", records[:7])
    return (prefix + checkpoint + block(b"N64P", records)
            + b"\nNEMU64_DONE reason=emux_exit steps=400 final_pc=0x0000000000000000 "
            + b"status=0x00000000 cause=0x00000000 epc=0x0000000000000000 "
            + b"vi_intr=1 sp_task=0 cic_seed=0x3F\n")


class PlatformInventory(unittest.TestCase):
    def test_host_predictions(self):
        groups = platform_records.inventory()
        self.assertEqual(len(groups), 55)
        words = [[g, cid, i, v] for g, rows in groups.items() for (cid, i), v in rows.items()]
        self.assertEqual(len(words), 5088)
        self.assertEqual(inventories.identity(words),
                         "c4c7c6cd4bf3378b646abbeb73d4e3fdff6f4a3b0032391854fc1f7fc353f2a8")


class Completion(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        objects = self.root / "objects"
        objects.mkdir()
        self.sha = sha256(b"test only").hexdigest()
        (objects / self.sha).write_bytes(b"test only")
        self.receipts = {}
        self.panels = {}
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
            if suite not in {"platform", "theorem", "pipeline-test"}:
                for i in range(count):
                    name = f"timing-{i+1:02}" if suite == "timing-mutations" else str(i)
                    if suite == "expanded":
                        name = "fill-8-0"
                    if suite == "standard-mutations":
                        name = check.MUTANTS[i].mutant_id
                    if suite == "vnull":
                        name = next(iter(check.vnull_words()))
                    self.add(gate, suite, mode, name)
        for name in ("M2", "M3", "M4", "M5"):
            self.add("P2", "theorem", "proof", name)
        for name in check.CRATES:
            self.add("P1", "holdout", "proof", name)

        test_holdout.fixture(self)
        self.pi()
        self.platform()
        test_pipeline.fixture(self, {"Base": 1})
        self.native_reports()
        for mocked in (patch.object(receipts.audit, "MUTANTS", check.MUTANTS[:1]),
                       patch.object(receipts.audit, "audit_static_hygiene", side_effect=lambda _: hygiene()),
                       patch.object(receipts, "controls", return_value=json.loads(json.dumps(controls()))),
                       patch.object(receipts.hidden_score, "identity", return_value={"runner_sha256": self.sha}),
                       patch.object(receipts.hidden_score, "totals", return_value={"cases": 1}),
                       patch.object(inventories, "renderer", side_effect=self.panels.copy),
                       patch.object(inventories, "commercial",
                                    side_effect=lambda *_: (self.sha, self.receipts.copy()))):
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_pipeline_generic_padding(self):
        i = next(i for i, row in enumerate(self.rows) if row["suite"] == "pipeline-test")
        self.plan.pop(i)
        self.rows.pop(i)
        check.FLOORS["G2", "pipeline-test", "pipeline"] = 6395
        for j in range(6395):
            self.add("G2", "pipeline-test", "pipeline", str(j))
        with self.assertRaisesRegex(ValueError, "pipeline-test"):
            self.run_check()

    def test_pipeline_full_inventory(self):
        self.plan.pop()
        self.rows.pop()
        check.FLOORS["G2", "pipeline-test", "pipeline"] = 6395
        test_pipeline.fixture(self, test_pipeline.TOTALS)
        self.assertEqual(self.run_check(), len(self.rows))
        self.rows[-1]["category"] = self.plan[-1]["category"] = "Base"
        with self.assertRaisesRegex(ValueError, "case membership"):
            self.run_check()

    def test_pipeline_identity(self):
        spec, row = self.plan[-1], self.rows[-1]
        for change in (dict(oracle="other"), dict(argv=spec["argv"][:-1]), dict(category="Cycle"),
                       dict(mode="default"), dict(input_sha256=self.sha), dict(case="substitute"),
                       dict(binary_sha256=self.raw(b"different")), dict(observed_sha256=self.sha)):
            with self.subTest(change=change), patch.dict(spec, change), patch.dict(row, change), \
                    self.assertRaisesRegex(ValueError, "pipeline-test|unexpected mode"):
                self.run_check()
        self.plan.append(dict(spec))
        self.rows.append(dict(row))
        with self.assertRaisesRegex(ValueError, "duplicate case"):
            self.run_check()
        del self.plan[-2:], self.rows[-2:]
        with self.assertRaisesRegex(ValueError, "pipeline-test"):
            self.run_check()

    def test_pipeline_nested_evidence(self):
        review, build, summary, receipt = self.pipeline_data
        result = summary["results"]["all-quick"]
        log = (self.root / "objects" / receipt["log_sha256"]).read_bytes()
        for target, change in (
                (receipt, dict(log_sha256=self.raw(log.replace(b"seed=0x3F", b"seed=0xFF")))),
                (receipt, dict(log_sha256=self.raw(log.replace(b"seed=0x3F", b"seed=0x91")))),
                (review, dict(cic_seed=0x91)), (review, dict(cic_seed=63.0)),
                (review, dict(reviewer=" ")), (review, dict(cases={"x": "Timing"})),
                (review, dict(registrations=[])), (build, dict(build_argv=["true"])),
                (build, dict(build_exit=False)), (build, dict(crates_sha256="other")),
                (build, dict(files={})), (build, dict(toolchain="")),
                (build, dict(build_log_sha256="a" * 64)), (receipt, dict(exit_code=False)),
                (receipt, dict(exit_code=1)), (receipt, dict(log_sha256="b" * 64)),
                (receipt, dict(log_sha256=self.raw(b"PASS"))), (summary, dict(source="other")),
                (summary, dict(pipeline=1)), (summary, dict(runner_sha256="other")),
                (summary, dict(memory_bytes=4194304)), (summary, dict(results={})),
                (result, dict(status="FAIL")), (result, dict(failed_lines=False)),
                (result, dict(rom_sha256=self.sha)), (result, dict(steps=28)),
                (result, dict(max_steps=27)), (result["counts"]["Base"], dict(failed=1)),
                (result["counts"]["Base"], dict(total=True))):
            with self.subTest(change=change), patch.dict(target, change):
                provenance = self.blob(dict(build, review_sha256=self.blob(review)))
                evidence = self.blob(dict(receipt, provenance_sha256=provenance,
                                          summary_sha256=self.blob(summary)))
                self.plan[-1].update(provenance_sha256=provenance)
                self.rows[-1].update(provenance_sha256=provenance, evidence_sha256=evidence)
                with self.assertRaises((ValueError, KeyError)):
                    self.run_check()

    def native_reports(self):
        for row in self.rows:
            if row["suite"] == "standard-mutations":
                row.update(killed=True, exit_code=101)
                self.audit = audit(check.MUTANTS[0])
                row["evidence_sha256"] = self.blob(self.audit)
            if row["suite"] == "expanded":
                inputs, outputs = self.panels["expanded", row["case"]]
                data = receipts.exact_row(self.root / "objects", row["case"], inputs, outputs)
                oracle = inventories.hidden_oracle
                identity = dict(revision=oracle.REVISION, angrylion_revision=oracle.ANGRYLION_REVISION,
                                inventory_sha256=oracle.INVENTORY_SHA)
                results = {row["case"]: dict(exit_code=0, log_sha256=self.sha)}
                self.generator = dict(identity=identity, results=results)
                self.report = dict(mode="default", identity={"runner_sha256": self.sha},
                                   controls=controls(), rows=[data], totals={"cases": 1},
                                   generator_receipt_sha256=self.blob(self.generator))
                row["evidence_sha256"] = self.blob(self.report)

    def raw(self, data):
        name = sha256(data).hexdigest()
        (self.root / "objects" / name).write_bytes(data)
        return name

    def blob(self, value):
        name = inventories.identity(value)
        (self.root / "objects" / name).write_bytes(sweep.encoded(value))
        return name

    def commercial(self, key):
        stream = int(key["case"]) < 62
        identity = dict(source="tas" if stream else "swarm_attract", slug=key["case"])
        telemetry = dict(vi=101, sp_tasks_run=1, rdp_cmds=1, stall_detected=False, exc0=1000000,
                         ctrl_polls=2, p1_reads=1, with_pad=int(stream), samples=int(stream),
                         unique_fb_crcs=1, cycles=sweep.FULL)
        receipt = dict(identity=identity, telemetry=telemetry, active=True, clean=True,
                       strict_gameplay=False, consumed=stream, argv=key["argv"])
        self.receipts[key["case"]] = receipt
        name = self.blob(identity)
        self.plan[-1].update(stimulus="stream" if stream else "attract", input_sha256=name)
        self.rows[-1].update(inventories.commercial_fields(receipt), input_sha256=name,
                             evidence_sha256=self.blob(receipt))

    def add(self, gate, suite, mode, case):
        key = dict(gate=gate, suite=suite, mode=mode, case=case, oracle="synthetic",
                   input_sha256=self.sha, binary_sha256=self.sha,
                   argv=["synthetic", "--" + mode], provenance_sha256=self.sha)
        ids = [k for k, v in check.REQUIRED.items() if v == gate]
        self.plan.append(dict(key, requirements=ids))
        self.rows.append(dict(key, evidence_sha256=self.sha, crates_sha256=self.sha, status="pass",
                              vi=101, sp=1, rdp=1, stall=False, exception0=1000000,
                              polls=1, samples=1, distinct_frames=2,
                              killed=8, survived=1, equivalent=0, invalid=0, timeout=0))

        self.plan[-1]["expected_sha256"] = self.sha
        self.rows[-1].update(observed_sha256=self.sha, proved=True, verdict="killed",
                             reviewer="synthetic", open=0, disputed=0)
        if suite == "commercial":
            self.commercial(key)
        if gate in {"R1", "R2"}:
            inputs = dict(dpc=self.sha)
            outputs = dict(rdram=self.sha, tmem=self.sha)
            if gate == "R2":
                inputs.update(init_hidden=self.sha, init_rdram=self.sha,
                              dpc=self.raw(receipts.seeded.SYNC), init_tmem=self.raw(bytes(4096)))
                outputs["tmem"] = self.raw(bytes(range(256)) * 16)
                outputs["hidden"] = self.sha
                self.rows[-1].update(different_bytes=dict.fromkeys(outputs, 0), hidden_different_bits=0)
            self.panels[suite, case] = inputs, outputs
            name = self.blob(inputs)
            self.plan[-1].update(outputs=dict(outputs), input_sha256=name)
            self.rows[-1].update(outputs=dict(outputs), input_sha256=name)
        if suite == "vnull":
            self.plan[-1]["expected"] = self.rows[-1]["observed"] = check.vnull_words()[case]
        if gate == "T1":
            del self.plan[-1]["expected_sha256"], self.rows[-1]["observed_sha256"]
            self.plan[-1].update(minimum=10, maximum=12)
            self.rows[-1]["observed"] = 12
        if suite == "restore":
            self.plan[-1]["checkpoints"] = ["a"]
            state = dict(cycle=100, polls=2, cursor=1, state_sha256=self.sha,
                         memory_sha256=self.sha, frame_sha256=self.sha)
            self.rows[-1]["continuations"] = {k: {"a": dict(state)}
                                              for k in ("cold1", "cold2", "restored")}

    def run_check(self, pin=None):
        data = json.dumps(dict(crates_sha256=self.sha, commercial_plan_sha256=self.sha, cases=self.plan)).encode()
        (self.root / "plan.json").write_bytes(data)
        actual = sha256(data).hexdigest()
        report = dict(crates_sha256=self.sha, plan_sha256=actual, cases=self.rows)
        (self.root / "results.json").write_text(json.dumps(report))
        return check.check_bundle(self.root, pin or actual, self.sha)

    def pi(self):
        rom = self.raw(b"test ROM")
        observer = self.raw(b"test runner with observation")
        for field, value in (("SIZES", [1]), ("OFFSETS", [0x780]), ("PI_DMA_SHA256", rom),
                             ("GOLDEN", self.raw(test_pi.ARCHIVE))):
            reduced = patch.object(pi, field, value)
            reduced.start()
            self.addCleanup(reduced.stop)
        i = next(i for i, spec in enumerate(self.plan) if spec["suite"] == "pi")
        self.pi_plan, self.pi_row = self.plan[i], self.rows[i]
        log = self.raw(test_pi.success())
        for row in (self.pi_plan, self.pi_row):
            row.update(case="ram-780-rom-0-size-1", input_sha256=rom, observer_sha256=observer,
                       oracle=pi.ORACLE, argv=pi.COMMAND)
        self.pi_plan.update(minimum=95, maximum=132)
        self.pi_native = test_pi.native_inputs(rom, self.sha, self.blob)
        self.pi_report = dict(native_report_sha256=self.blob(self.pi_native), outside_raw=0,
                              crates_sha256=self.sha, binary_sha256=self.sha, observer_sha256=observer,
                              input_sha256=rom, provenance_sha256=self.sha, argv=pi.COMMAND,
                              observer_argv=["pi_observer", "pi_dma_test.z64", "1000000000", "--pipeline"],
                              native_exit=0, observer_exit=0, native_stderr_sha256=sha256(b"").hexdigest(),
                              native_stdout_sha256=log, observer_stdout_sha256=log,
                              trace_sha256=self.raw(test_pi.TRACE))
        self.pi_row.update(observed=105, evidence_sha256=self.blob(self.pi_report))

    def test_pi_receipt(self):
        self.assertEqual(self.run_check(), len(self.rows))
        for change in (dict(native_exit=False), dict(observer_exit=1), dict(argv=["other"]), dict(status="FAIL"),
                       dict(observer_argv=pi.COMMAND), dict(input_sha256=self.sha),
                       dict(observer_stdout_sha256=self.sha), dict(native_stderr_sha256=self.sha),
                       dict(observer_sha256=self.sha), dict(binary_sha256="0"*64),
                       dict(crates_sha256="0"*64), dict(trace_sha256=self.sha),
                       dict(outside_raw=False), dict(outside_raw=1)):
            report = self.blob(dict(self.pi_report, **change))
            with self.subTest(change=change), patch.dict(self.pi_row, evidence_sha256=report), \
                    self.assertRaises(ValueError):
                self.run_check()
        for change in (dict(maximum=104), dict(minimum=106)):
            with patch.dict(self.pi_plan, change), self.assertRaisesRegex(ValueError, "timing band"):
                self.run_check()

    def test_pi_native_report(self):
        manifest = check.read(self.root / "objects" / self.pi_native["manifest_sha256"])
        fixture = manifest["tests"][0]
        row = self.pi_native["results"][0]
        for target, change in ((fixture, dict(source_revision="other")), (fixture, dict(pipeline_cycles=1)),
                               (self.pi_native, dict(pipeline=1)), (self.pi_native, dict(total_pass=True)),
                               (self.pi_native, dict(nemu_runner_sha256="0"*64)),
                               (row, dict(stdout_sha256=self.sha)), (row, dict(timing_cutoff=0)),
                               (row, dict(step_budget=500000000)), (row, dict(tail="SUCCESS"))):
            with self.subTest(change=change), patch.dict(target, change):
                native = self.blob(dict(self.pi_native, manifest_sha256=self.blob(manifest)))
                report = self.blob(dict(self.pi_report, native_report_sha256=native))
                with patch.dict(self.pi_row, evidence_sha256=report), self.assertRaisesRegex(ValueError, "PI"):
                    self.run_check()

    def platform(self):
        # A single real host profile with synthetic cold-boot sessions.
        words = {(1124, 0): 0, (1124, 1): 0, (1160, 0): 0, (1160, 1): 1 << 30,
                 (1160, 2): 1 << 30, (1160, 3): 0xc0000001, (1160, 4): 0, (1161, 0): 0,
                 (1161, 1): 4, (1161, 2): 0, (1161, 3): 0}
        reduced = patch.object(platform_records, "inventory", return_value={"next_ai": words})
        reduced.start()
        self.addCleanup(reduced.stop)
        records = [[seq, cid, i, 0, v, v, 0, 0]
                   for seq, ((cid, i), v) in enumerate(words.items(), 1)]
        roms = {name: self.raw(bytes.fromhex("80371240") + bytes([i]) * (0x101000 - 4))
                for i, name in enumerate(("next_ai", "next_ai-silent"))}
        self.manifest = {}
        for pipeline, mode in enumerate(("default", "pipeline")):
            self.manifest[mode] = {}
            for silent, name in enumerate(roms):
                nonce = 1 + 2*pipeline + silent
                log = platform_log(nonce, records, pipeline, silent)
                receipt = dict(profile=name, pipeline=bool(pipeline), nonce=f"{nonce:016x}",
                               domain="I_boot", reset="cold", controllers="none", discovery=False,
                               memory_bytes=8388608, max_steps=50000000, runner_sha256=self.sha,
                               rom_sha256=roms[name], steps=400, records=records)
                self.manifest[mode][name] = [self.blob(receipt), self.raw(log), roms[name], receipt["nonce"]]
            for (cid, i), word in words.items():
                self.add("G2", "platform", mode, f"next_ai-{cid}-{i}")
                argv = ["python3", "-B", "tests/hw_probes/run.py", "--platform", "--runner",
                        "tools/nemu64_runner/target/release/nemu64_runner"]
                if pipeline:
                    argv.append("--pipeline")
                for row in (self.plan[-1], self.rows[-1]):
                    row.update(argv=argv, input_sha256=self.blob(roms), oracle="run.EXPECTED",
                               effective_controllers="neutral channel 0, no Pak")
                del self.plan[-1]["expected_sha256"], self.rows[-1]["observed_sha256"]
                self.plan[-1]["expected"] = self.rows[-1]["observed"] = word
        self.bind_manifest()

    def bind_manifest(self):
        digest = self.blob(self.manifest)
        for row in self.rows:
            if row["suite"] == "platform":
                row["evidence_sha256"] = digest

    def test_platform_repeated_claims(self):
        self.assertEqual(self.run_check(), len(self.rows))
        for change, error in ((dict(case="invented"), "unknown platform"),
                              (dict(case="next_ai-1124-1"), "duplicate case"),
                              (dict(oracle="invented"), "platform identity"),
                              (dict(input_sha256=self.sha), "platform identity"),
                              (dict(argv=["other"]), "platform identity")):
            with self.subTest(change=change), ExitStack() as stack:
                for row in self.rows + self.plan:
                    if row["case"] == "next_ai-1124-0":
                        stack.enter_context(patch.dict(row, change))
                with self.assertRaisesRegex(ValueError, error):
                    self.run_check()
        i = next(i for i, row in enumerate(self.plan) if row["case"] == "next_ai-1124-0")
        for wrong in (False, 0.0, 1, "0"):
            with self.subTest(wrong=wrong), patch.dict(self.plan[i], expected=wrong), \
                    patch.dict(self.rows[i], observed=wrong), self.assertRaisesRegex(ValueError, "measurement"):
                self.run_check()
        with patch.dict(self.rows[i], evidence_sha256=self.sha), self.assertRaisesRegex(ValueError, "inconsistent"):
            self.run_check()

    def test_platform_controller_label_and_effective_state(self):
        self.assertEqual(self.run_check(), len(self.rows))
        i = next(i for i, row in enumerate(self.plan) if row["case"] == "next_ai-1124-0")
        spec, result = self.plan[i], self.rows[i]
        with patch.dict(spec, effective_controllers="none"), patch.dict(result, effective_controllers="none"):
            with self.assertRaisesRegex(ValueError, "effective controller"):
                self.run_check()
        for row in (spec, result):
            with patch.dict(row), self.assertRaisesRegex(ValueError, "effective controller"):
                del row["effective_controllers"]
                self.run_check()
        entry = self.manifest["default"]["next_ai"]
        receipt = check.read(self.root / "objects" / entry[0])
        self.assertEqual(receipt["controllers"], "none")
        entry[0] = self.blob(dict(receipt, controllers="neutral channel 0, no Pak"))
        self.bind_manifest()
        with self.assertRaisesRegex(ValueError, "platform receipt"):
            self.run_check()

    def test_platform_receipts(self):
        entry = self.manifest["pipeline"]["next_ai-silent"]
        receipt = check.read(self.root / "objects" / entry[0])
        for change in (dict(pipeline=1), dict(steps=401), dict(max_steps=400), dict(reset="warm"),
                       dict(runner_sha256="0"*64), dict(rom_sha256="0"*64), dict(profile="next_ai"),
                       dict(controllers="unknown"), dict(memory_bytes=4194304), dict(discovery=0),
                       dict(domain="other"), dict(records=receipt["records"][:-1])):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "platform receipt"):
                entry[0] = self.blob(dict(receipt, **change))
                self.bind_manifest()
                self.run_check()
        receipt["records"][0][5] = False
        entry[0] = self.blob(receipt)
        self.bind_manifest()
        with self.assertRaisesRegex(ValueError, "platform receipt"):
            self.run_check()

    def test_platform_transport(self):
        entries = self.manifest["pipeline"]
        entry = entries["next_ai"]
        original = entry.copy()
        log = (self.root / "objects" / entry[1]).read_bytes()
        for bad in (log.split(b"\n", 1)[1], b"RATTLEN64_PIPELINE enabled\n" + log,
                    log.replace(b"N64P 4e36", b"N64P 4e37"), log.replace(b"N64C 4e36", b"N64C 4e37"),
                    log[:log.index(b"N64C")] + log[log.index(b"N64P"):]):
            self.assertNotEqual(log, bad)
            entry[1] = self.raw(bad)
            self.bind_manifest()
            with self.assertRaises(ValueError):
                self.run_check()
        entry[:] = original
        entry[1] = entries["next_ai-silent"][1]
        self.bind_manifest()
        with self.assertRaisesRegex(ValueError, "unexpected header"):
            self.run_check()
        entry[:] = original
        entry[3] = 3
        self.bind_manifest()
        with self.assertRaisesRegex(ValueError, "invalid platform entry"):
            self.run_check()
        entry[3] = self.manifest["default"]["next_ai"][3]
        self.bind_manifest()
        with self.assertRaisesRegex(ValueError, "repeated platform nonce"):
            self.run_check()
        entries.pop("next_ai-silent")
        self.bind_manifest()
        with self.assertRaisesRegex(ValueError, "profile inventory"):
            self.run_check()

    def test_platform_changed_prediction_with_valid_crc(self):
        for mode, profiles in self.manifest.items():
            for name, entry in profiles.items():
                native = check.read(self.root / "objects" / entry[0])
                native["records"][0][4:6] = [1, 1]
                entry[0] = self.blob(native)
                entry[1] = self.raw(platform_log(int(entry[3], 16), native["records"],
                                                 mode == "pipeline", name.endswith("-silent")))
        self.bind_manifest()
        for plan, result in zip(self.plan, self.rows, strict=True):
            if plan["case"] == "next_ai-1124-0":
                plan["expected"] = result["observed"] = 1
        with self.assertRaisesRegex(ValueError, "expected 0x0"):
            self.run_check()

    def test_platform_rom(self):
        entry = self.manifest["pipeline"]["next_ai"]
        receipt = check.read(self.root / "objects" / entry[0])
        entry[2] = self.manifest["default"]["next_ai-silent"][2]
        entry[0] = self.blob(dict(receipt, rom_sha256=entry[2]))
        self.bind_manifest()
        with self.assertRaisesRegex(ValueError, "ROM differs"):
            self.run_check()
        image = self.manifest["default"]["next_ai"][2]
        (self.root / "objects" / image).unlink()
        with self.assertRaisesRegex(ValueError, "missing or altered artifact"):
            self.run_check()
        (self.root / "objects" / image).write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "altered artifact"):
            self.run_check()

    def test_complete_join_and_pin(self):
        self.assertEqual(self.run_check(), len(self.rows))
        with self.assertRaisesRegex(ValueError, "digest"):
            self.run_check("0" * 64)

    def test_live_requirements(self):
        self.assertEqual(len(check.REQUIRED), 81)
        self.assertEqual(set(check.REQUIRED.values()), set("R1 R2 C1 T1 P1 P2 G1 G2 G3 D1".split()))
        tree = check.ROOT / "_bmad-output/initiative-rattlen64-full-completion/tickets"
        if not tree.is_dir():
            return
        files = [p for p in tree.glob("*/tickets/story-*.md")
                 if not p.stem.endswith(("-result", "-plan"))]
        ids = [req for p in files for req in re.findall(r"^- \*\*(E\d+-REQ-\d+)", p.read_text(), re.M)]
        self.assertEqual(len(files), 27)
        self.assertEqual(len(ids), 81)
        self.assertCountEqual(ids, check.REQUIRED.keys())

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

    def test_holdout_summaries_without_panel(self):
        for row in self.rows:
            if row["suite"] == "holdout":
                row["evidence_sha256"] = self.sha
        with self.assertRaises(ValueError):
            self.run_check()

    def holdout_evidence(self, **changes):
        report = dict(self.holdout_report, results_sha256=self.raw(test_holdout.stream(self.jobs.values())))
        name = self.blob(report | changes)
        for row in self.rows:
            if row["suite"] == "holdout":
                row["evidence_sha256"] = name

    def test_holdout_rate_and_crate_floor(self):
        def survive(key):
            self.jobs[key] = test_holdout.synthetic_result(key, False, self.jobs[key]["binding"])

        for crate in check.CRATES:
            survive(f"{crate}-E8")
        # Even reviewing every E8 as equivalent cannot rescue a failing raw rate.
        reasons = {f"{crate}-E8": "synthetic control" for crate in check.CRATES}
        self.holdout_evidence(equivalent_sha256=self.blob(reasons))
        with self.assertRaisesRegex(ValueError, "raw holdout below 85%"):
            self.run_check()
        survive("rsp-E7")
        self.holdout_evidence()
        with self.assertRaisesRegex(ValueError, "crate floor rsp"):
            self.run_check()
        survive("bits-E7")
        survive("bits-E6")
        self.holdout_evidence()
        with self.assertRaisesRegex(ValueError, "crate floor bits"):
            self.run_check()

    def test_holdout_denominators_and_exact_boundary(self):
        rows = {r["case"]: r for r in self.rows if r["suite"] == "holdout"}
        for i, crate in enumerate(check.CRATES[:11]):
            key = f"{crate}-E8"
            job = self.jobs[key]
            if i < 8:
                # The native scorer treats test-only theorem failures as invalid.
                job["own"]["errors"] = [
                    f"error: the theorem of the tests of `rattlen64_{crate}` failed, so nothing is proved"]
                job["verdict"] = "invalid"
                counts = dict(killed=7, invalid=1)
            else:
                self.jobs[key] = test_holdout.synthetic_result(key, False, job["binding"])
                counts = dict(killed=7, survived=2)
            rows[crate].update(counts)
            rows[crate]["raw"].update(counts)
        self.holdout_evidence()
        self.assertEqual(self.run_check(), len(self.rows))  # 85 killed, 15 survived, 8 invalid.
        key = f"{check.CRATES[-1]}-E8"
        self.jobs[key] = test_holdout.synthetic_result(key, False, self.jobs[key]["binding"])
        self.holdout_evidence()
        with self.assertRaisesRegex(ValueError, "raw holdout below 85%"):
            self.run_check()

    def test_holdout_identity(self):
        i = next(i for i, r in enumerate(self.rows) if r["suite"] == "holdout")
        for change in (dict(case="other"), dict(mode="other"), dict(oracle="other"),
                       dict(argv=["other"]), dict(input_sha256=self.sha)):
            with self.subTest(change=change), patch.dict(self.plan[i], change), patch.dict(self.rows[i], change):
                with self.assertRaisesRegex(ValueError, "holdout"):
                    self.run_check()

    def test_holdout_evidence_join(self):
        for change in (dict(plan_sha256=self.sha), dict(provenance_sha256=self.sha),
                       dict(reviewer=" "), dict(equivalent_sha256=self.raw(b'{"a":1,"a":2}'))):
            self.holdout_evidence(**change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_check()
        for field in ("id", "plan_sha256", "crates_sha256", "worker_sha256"):
            with patch.dict(self.jobs["bits-E1"]["binding"], {field: self.sha}):
                self.holdout_evidence()
                with self.assertRaisesRegex(ValueError, "execution identity"):
                    self.run_check()
        self.holdout_evidence(equivalent_sha256=self.blob({"rsp-E9": "synthetic control"}))
        row = next(r for r in self.rows if r["suite"] == "holdout" and r["case"] == "rsp")
        with self.assertRaisesRegex(ValueError, "reviewed holdout summary"):
            self.run_check()
        row.update(survived=0, equivalent=1)
        self.assertEqual(self.run_check(), len(self.rows))
        row["raw"]["equivalent"] = False
        with self.assertRaisesRegex(ValueError, "raw holdout summary"):
            self.run_check()

    def test_holdout_freeze(self):
        for change in (dict(count=9.0), dict(timeout_seconds=901), dict(minimum_percent=80),
                       dict(strata={"E": 8, "N": 1}), dict(generator_sha256=self.sha),
                       dict(mutation_source_sha256=self.sha), dict(exclusions=[])):
            freeze = self.blob(self.protocol | change)
            self.holdout_evidence(provenance_sha256=freeze)
            for entry in self.plan + self.rows:
                if entry["suite"] == "holdout":
                    entry.update(provenance_sha256=freeze)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "protocol"):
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

    def test_plan_and_result_agree_on_wrong_inventory(self):
        self.assertEqual(self.run_check(), len(self.rows))
        for suite, change, error in (
                ("expanded", dict(outputs=dict(rdram=self.sha, tmem=self.sha)), "renderer output"),
                ("expanded", dict(input_sha256=self.sha), "renderer input"),
                ("expanded", dict(case="fake"), "unknown renderer"),
                ("commercial", dict(case="other"), "unexpected title"),
                ("commercial", dict(input_sha256=self.sha), "commercial identity"),
                ("commercial", dict(argv=["other"]), "commercial identity"),
                ("pi", dict(case="invented"), "unknown PI"),
                ("pi", dict(oracle="other"), "PI case identity"),
                ("pi", dict(input_sha256=self.sha), "PI case identity"),
                ("pi", dict(argv=["other"]), "PI case identity"),
                ("pi", dict(observer_sha256=self.sha), "observer reused"),
                ("platform", dict(oracle="other"), "unpaired"),
                ("platform", dict(input_sha256=self.blob(["new"])), "unpaired"),
                ("timing-mutations", dict(case="base-history"), "unknown timing")):
            i = next(i for i, spec in enumerate(self.plan) if spec["suite"] == suite)
            with self.subTest(suite=suite, change=change), patch.dict(self.plan[i], change),                     patch.dict(self.rows[i], change), self.assertRaisesRegex(ValueError, error):
                self.run_check()

    def test_required_observations(self):
        self.assertEqual(self.run_check(), len(self.rows))
        for suite, change, error in (
                ("expanded", dict(hidden_different_bits=1), "renderer differences"),
                ("expanded", dict(different_bytes={}), "renderer differences"),
                ("commercial", dict(samples=2), "commercial telemetry"),
                ("commercial", dict(strict_gameplay=True), "commercial telemetry"),
                ("commercial", dict(p1_reads=False), "commercial telemetry"),
                ("commercial", dict(cycles=20000000), "commercial telemetry"),
                ("playback", dict(samples=2), "playback"),
                ("pi", dict(observed=106), "Count observation"),
                ("pi", dict(observed=105.0), "invalid observed"),
                ("pi", dict(observer_sha256=self.sha), "PI case identity"),
                ("platform", dict(observed_sha256=None), "platform measurement"),
                ("cold", dict(observed_sha256="0" * 64), "measured output"),
                ("standard-mutations", dict(verdict="survived"), "mutation kill"),
                ("independent-review", dict(disputed=1), "incomplete review"),
                ("vnull", dict(observed="FFFFFFFF!"), "VNULL word"),
                ("theorem", dict(proved=1), "unproved"),
                ("fill", dict(argv=[]), "command"),
                ("fill", dict(provenance_sha256="0" * 64), "provenance")):
            row = next(r for r in self.rows if r["suite"] == suite)
            with self.subTest(suite=suite, change=change), patch.dict(row, change),                     self.assertRaisesRegex(ValueError, error):
                self.run_check()
        self.assertEqual(self.run_check(), len(self.rows))

    def test_attract_and_stream_are_distinct(self):
        row = next(r for r in self.rows if r["suite"] == "commercial" and not r["samples"])
        with patch.dict(row, samples=1), self.assertRaisesRegex(ValueError, "commercial telemetry"):
            self.run_check()
        spec = next(r for r in self.plan if r["suite"] == "commercial")
        receipt = self.receipts[spec["case"]]
        row = self.rows[self.plan.index(spec)]
        with patch.dict(receipt, consumed=False), patch.dict(row, evidence_sha256=self.blob(receipt)):
            with self.assertRaisesRegex(ValueError, "unconsumed"):
                self.run_check()
        self.assertEqual(self.run_check(), len(self.rows))


    def test_signed_contrast(self):
        i = next(i for i, r in enumerate(self.plan) if r["suite"] == "bit-20")
        spec, row = self.plan[i], self.rows[i]
        spec.update(minimum=-2763, maximum=-2000)
        row.update(observed=-2146)
        self.assertEqual(self.run_check(), len(self.rows))
        for bad in (-2764, -1999, -2146.0, False):
            with patch.dict(row, observed=bad), self.assertRaises(ValueError):
                self.run_check()
        with patch.dict(spec, expected_sha256=self.sha), self.assertRaisesRegex(ValueError, "mixed"):
            self.run_check()
        platform = next(s for s in self.plan if s["suite"] == "platform")
        with patch.dict(platform, minimum=0, maximum=5), self.assertRaisesRegex(ValueError, "mixed"):
            self.run_check()

    def test_renderer_native_receipt(self):
        self.assertEqual(self.run_check(), len(self.rows))
        row = next(r for r in self.rows if r["suite"] == "expanded")
        native = self.report["rows"][0]
        with patch.dict(self.generator, results={}):
            bad = dict(self.report, generator_receipt_sha256=self.blob(self.generator))
            with patch.dict(row, evidence_sha256=self.blob(bad)), self.assertRaisesRegex(ValueError, "generator"):
                self.run_check()
        for target, changes in (
                (native, dict(status="blocked_oracle")), (native, dict(stream_bytes=0)),
                (native["submission"], dict(sync_count=True)), (self.report, dict(rows=[])),
                (self.report["identity"], dict(runner_sha256="0" * 64)),
                (self.report["controls"], dict(rejected=[])), (self.report, dict(totals={})),
                (native["memory"]["hidden"], dict(different_bits=1)),
                (native["memory"]["tmem"], dict(actual_sha256=row["outputs"]["tmem"]))):
            with patch.dict(target, changes), patch.dict(row, evidence_sha256=self.blob(self.report)):
                with self.assertRaisesRegex(ValueError, "renderer"):
                    self.run_check()
        self.assertEqual(self.run_check(), len(self.rows))

    def test_standard_diagnostics(self):
        row = next(r for r in self.rows if r["suite"] == "standard-mutations")
        entry = self.audit["mutations"]["ledger"][0]
        self.assertEqual(self.run_check(), len(self.rows))
        with patch.dict(row, killed=False), self.assertRaisesRegex(ValueError, "contradictory"):
            self.run_check()
        for changes in (dict(exit_code=1), dict(killed=1), dict(verdict="SURVIVED"),
                        dict(refusal_excerpt=["error: syntax error"]), dict(refusal_excerpt=[]),
                        dict(refusal_excerpt=entry["refusal_excerpt"] + ["error: compiler"])):
            with patch.dict(entry, changes), patch.dict(row, evidence_sha256=self.blob(self.audit)):
                with self.assertRaisesRegex(ValueError, "proof rejection"):
                    self.run_check()


    def test_contradictory_audit(self):
        receipts.standard(self.audit)
        for field, value in self.audit["summary"].items():
            changed = not value if type(value) is bool else value + 1
            with self.subTest(field=field), patch.dict(self.audit["summary"], {field: changed}):
                with self.assertRaisesRegex(ValueError, "summary"):
                    receipts.standard(self.audit)
        proof = self.audit["cleanroom_prove"]
        for target, changes in (
                (self.audit["mutations"], dict(skipped=True)),
                (self.audit["mutations"], dict(skipped=0)),
                (self.audit["hygiene"], dict(passed=False)),
                (self.audit["kit_check"], dict(passed=False)),
                (self.audit["kit_check"], dict(exit_code=1)),
                (self.audit["antt_core"], dict(passed=False)),
                (self.audit["antt_core"], dict(kernels=["new"])),
                (proof, dict(crates_total=11)), (proof, dict(all_passed=False)),
                (proof, dict(crates={})), (proof["crates"]["rsp"], dict(passed=False)),
                (proof["crates"]["rsp"], dict(proved_fns=0))):
            with self.subTest(changes=changes), patch.dict(target, changes), self.assertRaises(ValueError):
                receipts.standard(self.audit)
        receipts.standard(self.audit)

    def test_m24_witness(self):
        spec = check.MUTANTS[23]
        report = audit(spec)
        entry = report["mutations"]["ledger"][0]
        headers = ("error: explicit tactic `grind` found no proof.",
                   "error: list a lemma about the terms that it did not look into, "
                   "or the instance that you need, `grind (h a)` — `grind` found no proof.")
        with patch.object(receipts.audit, "MUTANTS", [spec]):
            for header in headers:
                for word in ("55", "63"):
                    suffix = ")" if word == "55" else ",\n bit_and-two-pow-sub-one 5 (known.args.word / 64))"
                    output = (header + f"\n53 | grind (default_tactic, bit_and-two-pow-sub-one 6 known.args.word{suffix}"
                              f"\nthe goal fails, where it asks for equality, at `known.args.word` = `{word}`"
                              "\nerror: the theorem of `rattlen64_rsp` failed, so nothing is proved")
                    for text in (output, output.replace(word, "54"), output.replace("default_tactic", "other"),
                                 output + "\nerror: syntax failure"):
                        result = receipts.audit.classify_mutant_refusal(101, text, "rsp")
                        entry.update(killed=result[0], verdict=result[1], refusal_excerpt=result[2])
                        self.assertEqual(entry["killed"], text == output)
                        if text == output:
                            receipts.standard(report)
                        else:
                            with self.assertRaisesRegex(ValueError, "proof rejection"):
                                receipts.standard(report)


class FrozenInputs(unittest.TestCase):
    def test_renderer_inventory(self):
        panels = inventories.renderer()
        self.assertEqual(len(panels), 557)
        self.assertEqual(sum(s == "expanded" for s, _ in panels), 445)
        for name in inventories.hidden_oracle.sampling.NAMES:
            inputs, outputs = panels["expanded", name]
            self.assertEqual(set(inputs), {"init_rdram", "init_tmem", "init_hidden", "dpc"})
            self.assertEqual(set(outputs), {"rdram", "tmem", "hidden"})
        self.assertEqual(len(check.vnull_words()), 96)
        self.assertEqual(len({m.mutant_id for m in check.MUTANTS}), 25)

    def test_private_batch_adapter(self):
        """Synthetic log in the real sweep format, with no runner execution."""
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        batch = root / "commercial/batch"
        batch.mkdir(parents=True)
        (batch / ".lock").touch()
        (batch / "attempts").mkdir()
        case = dict(source="tas", pad_size=4, tv=1, eeprom=4, cic_seed=63, cic="CIC-6102",
                    historical_status=sweep.inputs.CLEAN, historical_vi=120, historical_sp=1,
                    rom_sha256="1" * 64)
        source, runner = "a" * 64, "b" * 64
        plan = dict(provenance=dict(crates_sha256=source, runner_sha256=runner),
                    cases={"test": case}, timeout_seconds=1)
        pin = inventories.identity(plan)
        (batch / "plan.json").write_bytes(sweep.encoded(plan))
        prior = None
        for limit in (sweep.CONTROL, sweep.FULL):
            folder = batch / str(limit) / "test"
            folder.mkdir(parents=True)
            counters = "0 1 2 1 3 4 12 6 1 1 0 0 0 0 0 12 15 8 0 1"
            lines = [f"C1 {limit} 1 4 4 63", f"TICK 18000000 60 {counters}"]
            if limit == sweep.FULL:
                lines.append(f"TICK 36000000 120 {counters}")
            lines += [f"MI {i} 0 0 0" for i in range(6)]
            lines += [f"IP {i} 0" for i in range(8)]
            lines.append(f"END {limit} {120 if limit == sweep.FULL else 60} {counters}")
            (folder / "stdout").write_text("\n".join(lines) + "\n")
            (folder / "stderr").touch()
            prior = sweep.receipt(folder, "test", case, pin, limit, prior)
            (folder / "receipt.json").write_bytes(sweep.encoded(prior))
        with patch.object(sweep.inputs, "STREAMS", {"tas": 1}),                 patch.object(sweep, "inventory", return_value=({}, plan)):
            report = sweep.summary(plan, {"test": prior})
            (batch / "report.json").write_bytes(sweep.encoded(report))
            self.assertEqual(inventories.commercial(root, source, pin), (runner, {"test": prior}))
            with self.assertRaisesRegex(ValueError, "commercial plan"):
                inventories.commercial(root, source, "0" * 64)
            with self.assertRaisesRegex(ValueError, "provenance"):
                inventories.commercial(root, "0" * 64, pin)
            with (batch / ".lock").open("rb") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                with self.assertRaises(BlockingIOError):
                    inventories.commercial(root, source, pin)
            with patch.object(sweep, "inventory", side_effect=[({}, plan), ({}, {})]):
                with self.assertRaisesRegex(ValueError, "drift"):
                    inventories.commercial(root, source, pin)
            (batch / "attempts").rmdir()
            (batch / "attempts").symlink_to(folder)
            with self.assertRaisesRegex(ValueError, "layout"):
                inventories.commercial(root, source, pin)
            (batch / "attempts").unlink()
            (batch / "attempts").mkdir()
            (folder / "stdout").write_text("\n".join(lines[:-1]) + "\n")
            with self.assertRaises(ValueError):
                inventories.commercial(root, source, pin)
