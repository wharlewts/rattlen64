"""Validate suite-native reports. No runner, hardware or proof jobs are launched."""
from hashlib import sha256
import re

import hidden_score
import seeded
import audit_proofs as audit
from tools.commercial_sweep import encoded


def controls():
    initial = dict(rdram=bytes(range(256)) * 16384, tmem=bytes(reversed(range(256))) * 16,
                   hidden=bytes([3, 0, 2, 1]) * (1 << 19))
    altered = dict(initial, hidden=initial["hidden"][:-1] + b"\0")
    return dict(status="exact", sync=hidden_score.compare(initial, initial),
                fault=hidden_score.compare(initial, altered),
                rejected=["short", "long", "high", "duplicate", "absent", "missing_path"])


def exact_row(objects, name, inputs, outputs):
    def logical(digest):
        return sha256(seeded.logical_tmem((objects / digest).read_bytes())).hexdigest()

    row = hidden_score.case_row(name)
    stream = (objects / inputs["dpc"]).read_bytes()
    if row["suite"].startswith("texture-load-"):
        stream += seeded.SYNC
    initial = {kind: inputs["init_" + kind] for kind in hidden_score.KINDS}
    initial["tmem"] = logical(initial["tmem"])
    final = dict(outputs, tmem=logical(outputs["tmem"]))
    memory = {k: dict(expected_sha256=h, actual_sha256=h, different_bytes=0)
              for k, h in final.items()}
    memory["hidden"]["different_bits"] = 0
    return dict(row, stream_bytes=len(stream), stream_sha256=sha256(stream).hexdigest(),
                submission=hidden_score.submission(stream), initial=initial, memory=memory,
                status="exact")


def renderer(report, objects, panels, source, runner):
    identity = hidden_score.identity(hidden_score.verify_seeded.ROOT, objects / runner, source, runner)
    if report["mode"] != "default" or encoded(report["identity"]) != encoded(identity):
        raise ValueError("renderer provenance differs")
    checks = controls()
    if encoded(report["controls"]) != encoded(checks):
        raise ValueError("renderer controls differ")
    rows = [exact_row(objects, name, inputs, outputs)
            for (suite, name), (inputs, outputs) in panels.items() if suite == "expanded"]
    if encoded(rows) != encoded(report["rows"]):
        raise ValueError("incomplete, blocked or different renderer measurements")
    if encoded(report["totals"]) != encoded(hidden_score.totals(rows, checks)):
        raise ValueError("renderer totals differ")


def proof_error(spec, messages):
    if type(messages) is not list or len(messages) != 1 or type(messages[0]) is not str:
        return False
    line = messages[0]
    if spec.mutant_id.startswith(("M05_", "M21_")):
        part = "0" if spec.mutant_id.startswith("M05_") else "1"
        return re.fullmatch(r"error: `omega`: the part `\." + part +
                            r"` of the goal does not follow from what it read\. "
                            r"All of that holds, and the part fails, at .*known\.args\.paddr.*", line)
    if spec.mutant_id.startswith("M24_"):
        return line in {
            "error: explicit tactic `grind` found no proof.",
            "error: list a lemma about the terms that it did not look into, "
            "or the instance that you need, `grind (h a)` — `grind` found no proof.",
        }
    function = re.escape(spec.function.split("::")[-1])
    return re.fullmatch(r"error: `(?:[\w]+-)*" + function +
                        r"` has goals that its tactic doesn't prove", line)


def duration(rows):
    seconds = [r["wall_sec"] for r in rows]
    if any(type(t) not in (float, int) or not 0 <= t < float("inf") for t in seconds):
        raise ValueError("invalid audit duration")
    return round(sum(seconds), 3)


def successful(job):
    return job["passed"] is True and type(job["exit_code"]) is int and job["exit_code"] == 0


def audit_base(report):
    hygiene = audit.audit_static_hygiene(hidden_score.verify_seeded.ROOT / "crates")
    if hygiene["passed"] is not True or encoded(hygiene) != encoded(report["hygiene"]):
        raise ValueError("failed or different static hygiene")
    proof, core = report["cleanroom_prove"], report["antt_core"]
    n = len(audit.CRATES)
    if any(type(proof[k]) is not int for k in ("crates_total", "crates_passed", "total_proved_fns")):
        raise ValueError("invalid proof counts")
    if (not successful(report["kit_check"]) or not successful(core)
            or core["kernels"] != ["new", "proved"] or proof["all_passed"] is not True
            or set(proof["crates"]) != set(audit.CRATES)
            or proof["crates_total"] != n or proof["crates_passed"] != n
            or proof["total_proved_fns"] != hygiene["total_fns"]):
        raise ValueError("failed or inconsistent audit base")
    for name, job in proof["crates"].items():
        if (not successful(job) or type(job["proved_fns"]) is not int
                or job["proved_fns"] != hygiene["crates"][name]["fn_count"]
                or type(job["rattle_steps"]) is not int or job["rattle_steps"] < 0):
            raise ValueError(f"failed or inconsistent crate proof {name}")
    return hygiene


def standard(report):
    summary, mutations = report["summary"], report["mutations"]
    if (mutations.get("skipped", False) is not False or mutations["all_killed"] is not True
            or type(mutations["ledger"]) is not list or len(mutations["ledger"]) != len(audit.MUTANTS)
            or any(type(mutations[k]) is not int or mutations[k] != len(audit.MUTANTS)
                   for k in ("mutants_killed", "mutants_total"))):
        raise ValueError("incomplete standard mutation audit")
    hygiene = audit_base(report)
    proof = report["cleanroom_prove"]
    seconds = duration(proof["crates"].values())
    mutation_seconds = duration(mutations["ledger"])
    expected = dict(audit.audit_verdict(True, mutations), crates_audited=len(audit.CRATES),
                    crates_proved=len(audit.CRATES), total_proved_fns=hygiene["total_fns"],
                    hygiene_violations=0, kit_check_passed=True, antt_core_passed=True,
                    mutants_killed=len(audit.MUTANTS), mutants_total=len(audit.MUTANTS),
                    total_cleanroom_prove_sec=seconds, total_mutation_sec=mutation_seconds)
    if (encoded(summary) != encoded(expected) or proof["total_cleanroom_prove_sec"] != seconds
            or mutations["total_mutation_sec"] != mutation_seconds):
        raise ValueError("contradictory audit summary")
    rows = {entry["mutant_id"]: entry for entry in mutations["ledger"]}
    for spec in audit.MUTANTS:
        entry = rows.get(spec.mutant_id, {})
        expected = dict(crate=spec.crate, file=spec.rel_path, function=spec.function,
                        invariant_class=spec.invariant_class, description=spec.description,
                        verdict="KILLED_BY_PROVER (rc=101)")
        if (not expected.items() <= entry.items() or entry["killed"] is not True
                or type(entry["exit_code"]) is not int or entry["exit_code"] != 101
                or not proof_error(spec, entry["refusal_excerpt"])):
            raise ValueError(f"missing proof rejection {spec.mutant_id}")


def generator(receipt, panels):
    oracle = hidden_score.oracle
    identity = receipt["identity"]
    if (identity["revision"] != oracle.REVISION
            or identity["angrylion_revision"] != oracle.ANGRYLION_REVISION
            or identity["inventory_sha256"] != oracle.INVENTORY_SHA):
        raise ValueError("different generator provenance")
    requests = {oracle.request_id(name) for suite, name in panels if suite == "expanded"}
    results = receipt["results"]
    if type(results) is not dict or set(results) != requests:
        raise ValueError("incomplete generator inventory")
    for row in results.values():
        if (set(row) != {"exit_code", "log_sha256"} or type(row["exit_code"]) is not int
                or row["exit_code"] != 0 or not re.fullmatch("[a-f0-9]{64}", row["log_sha256"])):
            raise ValueError("failed generator request")
