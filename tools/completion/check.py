"""Offline release evidence preflight. Passing this join permits independent review."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import subprocess

import inventories
import holdout_records
import receipts
import platform_records
import pi_records
import pipeline_records
from inventories import unique

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/verify_cleanroom"))
from replay_core import tree_digest
from audit_proofs import CRATES, MUTANTS
sys.path.insert(0, str(ROOT / "tools/timing_candidate"))
from check_evidence import check_wave4_replays
from g1_panel import plan as timing_plan

DATA = ROOT / "docs/validation"
VARIANTS = {"overlap", "overlap-lane", "wait", "wait-lane"}
# Story order within each epic. Each story owns three acceptance requirements.
STORIES = (("R1", "R1", "R1", "R2", "R2"), ("C1",) * 5, ("T1",) * 4,
           ("P1", "P1", "P2", "P2", "P2", "P2", "P1"),
           ("G1", "G2", "G3"), ("D1",) * 3)
REQUIRED = {f"E{epic:02}-REQ-{3*i+j:02}": gate
            for epic, stories in enumerate(STORIES, 1)
            for i, gate in enumerate(stories) for j in range(1, 4)}
IDENTITY = ("gate", "suite", "case", "mode", "oracle")
# Distinct cases, not repetitions for multiple acceptance criteria.
FLOORS = {
    ("R1", "fill", "default"): 20, ("R1", "copy", "default"): 4,
    ("R1", "one-cycle", "default"): 4, ("R1", "transfer", "default"): 84,
    ("R2", "expanded", "default"): 445, ("C1", "commercial", "default"): 317,
    ("T1", "cp1", "pipeline"): 40, ("T1", "cpu", "pipeline"): 42,
    ("T1", "pi", "pipeline"): 24512, ("T1", "paired", "pipeline"): 36,
    ("T1", "hot", "pipeline"): 36, ("T1", "no-vi", "pipeline"): 114,
    ("T1", "bit-13", "pipeline"): 6, ("T1", "bit-20", "pipeline"): 6,
    ("P2", "warm", "silicon"): 1, ("P2", "cold", "silicon"): 1,
    ("P2", "theorem", "proof"): 4,
    ("G1", "standard-mutations", "proof"): 25,
    ("G1", "timing-mutations", "proof"): 13,
    ("G2", "platform", "default"): 5088, ("G2", "platform", "pipeline"): 5088,
    ("G2", "vnull", "default"): 96, ("G2", "vnull", "pipeline"): 96,
    ("G2", "pipeline-test", "pipeline"): 6395,
    ("D1", "playback", "consumer"): 5, ("D1", "restore", "consumer"): 1,
    ("G3", "independent-review", "review"): 1,
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def blob_path(folder, name):
    require(isinstance(name, str) and re.fullmatch("[0-9a-f]{64}", name), "invalid SHA-256")
    path = folder / name
    require(path.is_file() and not path.is_symlink() and path.stat().st_size,
            f"missing or altered artifact {name}")
    return path


def check_blob(folder, name):
    require(digest(blob_path(folder, name)) == name, f"missing or altered artifact {name}")


def index(rows):
    require(type(rows) is list and rows, "empty case list")
    result = {}
    for row in rows:
        key = tuple(row[k] for k in IDENTITY)
        require(all(type(x) is str and x.strip() == x and x for x in key), "invalid case key")
        require(key not in result, f"duplicate case {key}")
        result[key] = row
    return result


def number(record, field, signed=False):
    value = record[field]
    require(type(value) is int and (signed or value >= 0), f"invalid {field}")
    return value


def check_restore(spec, row):
    ids = spec["checkpoints"]
    require(type(ids) is list and ids and all(isinstance(k, str) and k.strip() for k in ids)
            and len(ids) == len(set(ids)), "empty or repeated checkpoint")
    runs = row["continuations"]
    require(type(runs) is dict and set(runs) == {"cold1", "cold2", "restored"},
            "missing continuation")
    for states in runs.values():
        require(type(states) is dict and set(states) == set(ids), "different checkpoint inventory")
        for state in states.values():
            for field in ("cycle", "polls", "cursor"):
                number(state, field)
            for field in ("state_sha256", "memory_sha256", "frame_sha256"):
                require(re.fullmatch("[0-9a-f]{64}", state[field]), f"invalid {field}")
    for checkpoint in ids:
        require(runs["cold1"][checkpoint] == runs["cold2"][checkpoint] == runs["restored"][checkpoint],
                f"divergent checkpoint {checkpoint}")


def renderer_case(key, spec, row, panels, blobs):
    _, suite, case, _, _ = key
    require((suite, case) in panels, f"unknown renderer case {key}")
    inputs, outputs = panels.pop((suite, case))
    require(spec["input_sha256"] == inventories.identity(inputs), f"renderer input mismatch {key}")
    blobs.update(inputs.values())
    require(spec["outputs"] == row["outputs"] == outputs, f"renderer output mismatch {key}")
    if suite == "expanded":
        differences = row.get("different_bytes")
        require(type(differences) is dict and differences.keys() == outputs.keys()
                and all(number(differences, k) == 0 for k in outputs)
                and number(row, "hidden_different_bits") == 0, f"renderer differences {key}")
    blobs.update(outputs.values())


def commercial_case(key, spec, row, batch):
    runner, receipts = batch
    case = key[2]
    require(case in receipts, f"unexpected title {case}")
    receipt = receipts.pop(case)
    inputs = receipt["identity"]
    require(spec["stimulus"] == ("stream" if inputs["source"] == "tas" else "attract")
            and spec["binary_sha256"] == runner and spec["argv"] == receipt["argv"]
            and spec["input_sha256"] == inventories.identity(inputs)
            and row["evidence_sha256"] == inventories.identity(receipt),
            f"commercial identity mismatch {case}")
    fields = inventories.commercial_fields(receipt)
    require(all(type(row.get(k)) is type(v) and row[k] == v for k, v in fields.items()),
            f"commercial telemetry mismatch {case}")
    require(number(row, "vi") > 100 and number(row, "sp") > 0 and number(row, "rdp") > 0
            and row["stall"] is False and number(row, "exception0") <= 1000000,
            f"commercial activity or clean-run failure {case}")
    if spec["stimulus"] == "stream":
        require(0 < number(row, "samples") <= number(row, "with_pad") <=
                number(row, "p1_reads") <= number(row, "polls"), f"unconsumed input {case}")


def vnull_words():
    observations = read(DATA / "vnull-silicon-replay.json")["measurements"]["observations"]
    words = {f"{stage}-{i}": value for stage, values in observations.items()
             for i, value in enumerate(values)}
    require(len(words) == 96, "incomplete VNULL silicon fixture")
    return words


def measure(key, spec, row, blobs, words):
    gate, suite, case, mode, _ = key
    if gate == "T1" and (gate, suite, mode) in FLOORS:
        signed = suite in {"bit-13", "bit-20"}
        lo, hi = number(spec, "minimum", signed), number(spec, "maximum", signed)
        require(lo <= number(row, "observed", signed) <= hi, f"outside frozen timing band {key}")
    elif (gate, suite) == ("D1", "restore"):
        check_restore(spec, row)
    elif (gate, suite) == ("D1", "playback"):
        require(0 < number(row, "samples") <= number(row, "polls")
                and number(row, "vi") > 0 and number(row, "distinct_frames") >= 2,
                f"no verified playback {key}")
    elif gate == "G1" and suite in {"standard-mutations", "timing-mutations"}:
        require(row.get("verdict") == "killed", f"missing mutation kill {key}")
        if suite == "timing-mutations":
            require(case in {f"timing-{i:02}" for i in range(1, 14)}, f"unknown timing edit {case}")
        else:
            require(case in {m.mutant_id for m in MUTANTS}, f"unknown standard mutation {case}")
            require(row.get("killed") is True and number(row, "exit_code") == 101,
                    f"contradictory standard mutation result {case}")
    elif (gate, suite) == ("G2", "vnull"):
        require(case in words and words[case] == spec["expected"] == row["observed"],
                f"different VNULL word {key}")
    elif (gate, suite) == ("P2", "theorem"):
        require(case in {"M2", "M3", "M4", "M5"} and row.get("proved") is True,
                f"unproved milestone {key}")
    elif (gate, suite) == ("G3", "independent-review"):
        require(number(row, "open") == 0 and number(row, "disputed") == 0
                and type(row["reviewer"]) is str and row["reviewer"].strip(), "incomplete review")
    elif "minimum" in spec or "maximum" in spec:
        require(number(spec, "minimum") <= number(row, "observed") <= number(spec, "maximum"),
                f"outside frozen band {key}")
    else:
        require("expected_sha256" in spec and spec["expected_sha256"] == row.get("observed_sha256"),
                f"missing or different measured output {key}")
        blobs.add(spec["expected_sha256"])


def check_identity(key, spec, row, source, blobs):
    require(row["status"] == "pass" and row["crates_sha256"] == source, f"open case {key}")
    bounds = {"minimum", "maximum"}
    if bounds.intersection(spec) or bounds.intersection(row):
        require(bounds <= spec.keys() and not any(
            k in record for record in (spec, row) for k in ("expected_sha256", "observed_sha256")),
            f"mixed or incomplete measurement {key}")
    argv = spec.get("argv")
    require(type(argv) is list and argv and all(type(v) is str and v.strip() for v in argv)
            and row.get("argv") == argv, f"command differs for {key}")
    for field in ("binary_sha256", "input_sha256", "provenance_sha256"):
        require(field in spec and spec[field] == row.get(field), f"{field} differs for {key}")
        blobs.add(row[field])
    blobs.add(row["evidence_sha256"])


def check_inventory(cases, pairs):
    require(cases.get(("P2", "theorem", "proof")) == {"M2", "M3", "M4", "M5"},
            "incomplete proof milestones")
    for key, minimum in FLOORS.items():
        n = len(cases.get(key, ()))
        require(n >= minimum, f"{key} has {n} cases, need {minimum}")
    for suite in ("platform", "vnull"):
        require(pairs[suite, "default"] == pairs[suite, "pipeline"], f"unpaired {suite} cases")


def suite_evidence(objects, actual, source, panels):
    def shared(gate, suite, field):
        values = {r[field] for key, r in actual.items() if key[:2] == (gate, suite)}
        require(len(values) == 1, f"inconsistent {suite} {field}")
        return values.pop()

    receipts.standard(read(objects / shared("G1", "standard-mutations", "evidence_sha256")))
    report = read(objects / shared("R2", "expanded", "evidence_sha256"))
    check_blob(objects, report["generator_receipt_sha256"])
    receipts.generator(read(objects / report["generator_receipt_sha256"]), panels)
    receipts.renderer(report, objects, panels, source, shared("R2", "expanded", "binary_sha256"))


def check_bundle(folder, pin, source):
    plan = (folder / "plan.json").read_bytes()
    require(sha256(plan).hexdigest() == pin, "reviewed plan digest differs")
    frozen = json.loads(plan, object_pairs_hook=unique)
    report = read(folder / "results.json")
    require(frozen["crates_sha256"] == report["crates_sha256"] == source, "wrong candidate")
    require(report["plan_sha256"] == pin, "results refer to another plan")
    expected, actual = index(frozen["cases"]), index(report["cases"])
    require(expected.keys() == actual.keys(), "missing, extra or relabeled cases")
    covered, blobs, cases, pairs = set(), set(), {}, {}
    words = vnull_words()
    panels = inventories.renderer()
    original = panels.copy()
    batch = inventories.commercial(folder, source, frozen["commercial_plan_sha256"])
    reserved = {(g, s) for g, s, _ in FLOORS}
    split = Counter()
    for key, spec in expected.items():
        gate, suite, case, mode, oracle = key
        ids = spec["requirements"]
        require(type(ids) is list and ids and len(ids) == len(set(ids)) and
                all(REQUIRED.get(req) == gate for req in ids), f"wrong requirements {key}")
        covered.update(ids)
        group = gate, suite, mode
        require(group in FLOORS or (gate, suite) not in reserved, f"unexpected mode {key}")
        seen = cases.setdefault(group, set())
        require(case not in seen, f"repeated case {key}")
        seen.add(case)
        row = actual[key]
        check_identity(key, spec, row, source, blobs)
        if gate == "G2" and suite in {"platform", "vnull"}:
            pairs.setdefault((suite, mode), {})[case] = oracle, spec["input_sha256"]
            if suite == "platform":
                continue  # Joined to raw paired observations after generic identity checks.
        if group in FLOORS and gate in {"R1", "R2"}:
            renderer_case(key, spec, row, panels, blobs)
        elif group == ("C1", "commercial", "default"):
            commercial_case(key, spec, row, batch)
            split[spec["stimulus"]] += 1
        elif (gate, suite) == ("G2", "pipeline-test"):
            continue  # The native report scores categories, not individual IDs.
        elif (gate, suite) == ("P1", "holdout"):
            continue  # Joined to the complete worker stream below.
        else:
            measure(key, spec, row, blobs, words)
    require(covered == set(REQUIRED), f"uncovered requirements {sorted(set(REQUIRED)-covered)}")
    require(not panels, "incomplete renderer manifest")
    require(not batch[1] and split == {"stream": 62, "attract": 255}, "wrong commercial manifest split")
    check_inventory(cases, pairs)
    for name in blobs:
        check_blob(folder / "objects", name)

    def load(name):
        data = blob_path(folder / "objects", name).read_bytes()
        require(sha256(data).hexdigest() == name, f"missing or altered artifact {name}")
        return data

    holdout_records.verify(actual, load, source)
    pi_records.verify(expected, actual, load, source)
    platform_records.verify(expected, actual, load)
    pipeline_records.verify(expected, actual, load, source)
    suite_evidence(folder / "objects", actual, source, original)
    return len(actual)


def coverage(source):
    audit = read(DATA / "console-audit.json")
    deps = read(DATA / "dependency-coverage.json")
    require(audit["inventory"]["tree"] == deps["tree"] == source, "stale audit or dependencies")
    require(deps["policies"]["strict"] is True and deps["policies"]["used_functional"] is True,
            "dependency policy disabled")
    for total, covered, floor in (("public", "covered", 402), ("called", "called_covered", 29)):
        n = deps["totals"][total]
        require(type(n) is int and n >= floor and type(deps["totals"][covered]) is int
                and deps["totals"][covered] == n, f"incomplete {total} coverage")
    variants = read(DATA / "wave4-timing-replay.json")
    require(set(variants) == VARIANTS, "missing or extra timing tree")
    gaps = []
    for name, report in [("main", audit), *variants.items()]:
        inv = report["inventory"]
        require(inv["tree"] == report["replay"]["crates_sha256"], f"stale {name} replay")
        n, done = inv["functions"], inv["annotated"]
        require(type(n) is int and type(done) is int and 0 <= done <= n and n > 0, "invalid counts")
        print(f"{name} postconditions {done}/{n} ({done/n:.1%})")
        if done != n:
            gaps.append(f"G1 {name} needs {n-done} more annotated functions")
    return gaps


def timing_gaps():
    gaps = []

    def inspect(name, tree):
        edits = timing_plan(tree)["mutants"]
        distinct = {(r["file"], r["line"], r["after"]) for r in edits if r["before"] != r["after"]}
        if len(distinct) < 13 or len(distinct) != len(edits):
            gaps.append(f"G1 {name} has {len(distinct)} distinct timing edits, need 13 unique kills")

    try:
        gaps.extend(check_wave4_replays(inspect) or [])
    except (ValueError, OSError, KeyError, TypeError) as exc:
        gaps.append(f"G1 timing evidence incomplete: {exc}")
    return gaps


def main():
    source = tree_digest(ROOT / "crates")
    print("Candidate", source)
    gaps = []
    try:
        gaps.extend(coverage(source))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        gaps.append(f"G1 {exc}")
    gaps.extend(timing_gaps())
    folder, pin = os.getenv("RELEASE_BUNDLE"), os.getenv("PLAN_SHA256")
    if not folder or not pin:
        gaps.append("Supply RELEASE_BUNDLE and independently frozen PLAN_SHA256 for "
                    + ", ".join(sorted(set(REQUIRED.values()))))
    else:
        try:
            print("Matched cases", check_bundle(Path(folder), pin, source))
        except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            gaps.append(f"Evidence join failed: {exc}")
    for reason in gaps:
        print("OPEN", reason)
    if not gaps:
        print("Evidence ready for independent review. No automatic certification.")
    return int(bool(gaps))


if __name__ == "__main__":
    sys.exit(main())
