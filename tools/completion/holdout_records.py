"""Offline P1 join. Recheck the supplied draw only. Never start proof workers."""
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from types import SimpleNamespace

from inventories import unique
from tools.commercial_sweep import encoded
from tools.proof_mutation import mutate

ROOT = Path(__file__).resolve().parents[2]
CRATES = ROOT / "crates"
COMMAND = ["python3", "-B", "tools/proof_mutation/mutate.py", "run", "--crates", "crates",
           "--mutants", "plan.json", "--scratch", "jobs", "--out", "results.jsonl"]
ORACLE = "proof-mutation"
# Published draws include goals-overnight.md (20261230) and AGENT_HANDOFF.md (20261237–39).
SPENT = (20261228, 20261229, 20261230, 20261231, 20261232, 20261234,
         20261235, 20261236, 20261237, 20261238, 20261239)
OUTCOMES = ("killed", "survived", "equivalent", "invalid", "timeout")
STRONG = ("n64", "rsp", "vr4300")
BASES = {"base-history": "history", "base-n64": "n64"}
GENERATOR = ROOT / "tools/proof_mutation/mutate.py"
SCANNER = ROOT / "tools/verify_cleanroom/audit_proofs.py"


def protocol(source, binary):
    """Freeze this object before the seed is chosen."""
    return dict(crates_sha256=source, mutation_source_sha256=mutate.digest(CRATES),
                generator_sha256=sha256(GENERATOR.read_bytes()).hexdigest(),
                scanner_sha256=sha256(SCANNER.read_bytes()).hexdigest(),
                binary_sha256=binary, argv=COMMAND, count=9, strata={"E": 9, "N": 0},
                timeout_seconds=900, timeout_allowed=False, excluded_seeds=list(SPENT),
                score="killed/(killed+survived)", minimum_percent=85,
                scores=["raw", "reviewed"], crate_floor=6, stronger_floor=7,
                stronger_crates=list(STRONG), exclusions=["invalid", "reviewed-equivalent-survivors"])


def replay(crates, seed):
    # Use the native ordering and sampler. Capture its single write in memory.
    output = []
    args = SimpleNamespace(crates=crates, seed=seed, count=9,
                           out=SimpleNamespace(write_text=output.append))
    with redirect_stdout(StringIO()):
        mutate.gen(args)
    return json.loads(output[0])


def bind(plan, crates, source):
    """Bind a complete native plan, including historical plans, without grading it."""
    if type(plan["seed"]) is not int or "worker_sha256" in plan:
        raise ValueError("expected an unbound native holdout plan")
    if plan["crates_sha256"] != source or type(plan["count"]) is not int or plan["count"] != 9:
        raise ValueError("wrong holdout source or draw count")
    expected = [(f"{crate}-E{i}", crate) for crate in mutate.CRATES for i in range(1, 10)]
    edits = plan["mutants"]
    if (type(edits) is not list or len(edits) != 108 or
            [(m["id"], m["crate"]) for m in edits] != expected or
            any(m["annotated"] is not True for m in edits)):
        raise ValueError("different holdout draw inventory")
    if encoded(plan) != encoded(replay(crates, plan["seed"])):
        raise ValueError("different generated holdout plan")
    workers = {m["id"]: mutate.digest(crates, m) for m in edits}
    if source in workers.values():
        raise ValueError("unchanged holdout worker source")
    return dict(plan, worker_sha256=workers)


def check_plan(plan, source):
    if type(plan["seed"]) is not int or plan["seed"] in SPENT:
        raise ValueError("invalid or spent holdout seed")
    if "worker_sha256" not in plan:
        raise ValueError("missing holdout worker sources")
    native = {k: v for k, v in plan.items() if k != "worker_sha256"}
    if plan["worker_sha256"] != bind(native, CRATES, source)["worker_sha256"]:
        raise ValueError("different holdout worker sources")


def diagnostic(job, crate):
    if type(job) is not dict or set(job) != {"rc", "seconds", "errors", "goals"}:
        raise ValueError("incomplete proof diagnostic or timeout")
    rc, seconds, errors, goals = (job[k] for k in ("rc", "seconds", "errors", "goals"))
    if (type(rc) is not int or rc not in (0, 101) or
            type(seconds) not in (int, float) or not 0 <= seconds <= 900 or
            type(errors) is not list or len(errors) > 12 or
            any(type(e) is not str or not re.fullmatch(r"error: [^\r\n]{1,393}", e) for e in errors) or
            type(goals) is not list or len(goals) > 20 or
            any(type(g) is not str or not re.fullmatch(r"[\w-]+-(?:returns[\w-]*|allowed)", g)
                for g in goals) or goals != sorted(set(goals))):
        raise ValueError("invalid proof diagnostic")
    if bool(rc) != bool(errors) or (not rc and goals):
        raise ValueError("contradictory proof diagnostic")
    terminal = f"error: the theorem of `rattlen64_{crate}` failed, so nothing is proved"
    for line in errors:
        if line.startswith(("error: the theorem of ", "error: the contracts of ")):
            expected = rf"error: the (theorem|contracts) of (the tests of )?`rattlen64_{crate}` failed, so nothing is proved"
            if not re.fullmatch(expected, line):
                raise ValueError("wrong proof crate diagnostic")
    if mutate.verdict(job) == "killed" and errors[-1] != terminal:
        raise ValueError("wrong terminal theorem diagnostic")


def outcomes(plan, pin, data, reviews):
    # Strictly decode before mutate.verdict joins errors or interprets bool as rc=0.
    lines = data.decode().splitlines()
    crates = BASES | {m["id"]: m["crate"] for m in plan["mutants"]}
    for line in lines:
        row = json.loads(line, object_pairs_hook=unique)
        key = row["id"]
        fields = {"id", "own", "verdict"}
        if "worker_sha256" in plan:
            fields.add("binding")
        if "n64" in row:
            fields.add("n64")
            diagnostic(row["n64"], "n64")
        if key not in crates or set(row) != fields:
            raise ValueError("unexpected holdout result")
        diagnostic(row["own"], crates[key])
    rows = mutate.checked_results(plan, lines, plan_sha256=pin)
    if any(rows[key]["verdict"] != "survived" for key in BASES):
        raise ValueError("failed holdout control")
    raw = {key: row["verdict"] for key, row in rows.items() if key not in BASES}
    if type(reviews) is not dict or any(
            raw.get(key) != "survived" or type(reason) is not str or not reason.strip()
            for key, reason in reviews.items()):
        raise ValueError("invalid holdout equivalence review")
    return raw, raw | dict.fromkeys(reviews, "equivalent")


def scores(edits, verdicts):
    counts = {crate: Counter(dict.fromkeys(OUTCOMES, 0)) for crate in mutate.CRATES}
    for m in edits:
        counts[m["crate"]][verdicts[m["id"]]] += 1
    return counts


def thresholds(counts, label):
    killed = survived = 0
    for crate, row in counts.items():
        k = row["killed"]
        if k < 6 or (crate in STRONG and k < 7):
            raise ValueError(f"{label} crate floor {crate}")
        killed += k
        survived += row["survived"]
    if killed * 100 < 85 * (killed + survived):
        raise ValueError(f"{label} holdout below 85%")


def verify(actual, load, source):
    rows = {}
    for (gate, suite, case, mode, oracle), row in actual.items():
        if (gate, suite) != ("P1", "holdout"):
            continue
        if mode != "proof" or oracle != ORACLE or row["argv"] != COMMAND or case in rows:
            raise ValueError("wrong holdout identity")
        rows[case] = row
    if rows.keys() != set(mutate.CRATES):
        raise ValueError("missing or extra holdout crate")

    def shared(field):
        values = {row[field] for row in rows.values()}
        if len(values) != 1:
            raise ValueError(f"inconsistent holdout {field}")
        return values.pop()

    pin = shared("input_sha256")
    binary, freeze = shared("binary_sha256"), shared("provenance_sha256")
    frozen = protocol(source, binary)
    if encoded(json.loads(load(freeze), object_pairs_hook=unique)) != encoded(frozen):
        raise ValueError("different holdout protocol")
    load(frozen["generator_sha256"])
    load(frozen["scanner_sha256"])
    plan = json.loads(load(pin), object_pairs_hook=unique)
    check_plan(plan, frozen["mutation_source_sha256"])
    report = json.loads(load(shared("evidence_sha256")), object_pairs_hook=unique)
    if (report["plan_sha256"] != pin or report["provenance_sha256"] != freeze or
            report["binary_sha256"] != binary or type(report["reviewer"]) is not str or
            not report["reviewer"].strip()):
        raise ValueError("different holdout receipt")
    reviews = json.loads(load(report["equivalent_sha256"]), object_pairs_hook=unique)
    raw, reviewed = outcomes(plan, pin, load(report["results_sha256"]), reviews)
    for label, verdicts in (("raw", raw), ("reviewed", reviewed)):
        counts = scores(plan["mutants"], verdicts)
        thresholds(counts, label)
        for crate, row in rows.items():
            summary = row["raw"] if label == "raw" else {k: row[k] for k in OUTCOMES}
            if encoded(summary) != encoded(counts[crate]):
                raise ValueError(f"different {label} holdout summary {crate}")
