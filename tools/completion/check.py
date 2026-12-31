"""Offline release evidence preflight. Passing this join permits independent review."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/verify_cleanroom"))
from replay_core import tree_digest
from audit_proofs import CRATES
sys.path.insert(0, str(ROOT / "tools/timing_candidate"))
from check_evidence import check_wave4_replays
from frame_panel import plan as timing_plan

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
    ("R2", "expanded", "default"): 72, ("C1", "commercial", "default"): 317,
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


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON field")
    return obj


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_blob(folder, name):
    require(isinstance(name, str) and re.fullmatch("[0-9a-f]{64}", name), "invalid SHA-256")
    path = folder / name
    require(path.is_file() and not path.is_symlink() and path.stat().st_size
            and digest(path) == name, f"missing or altered artifact {name}")


def index(rows):
    require(type(rows) is list and rows, "empty case list")
    result = {}
    for row in rows:
        key = tuple(row[k] for k in IDENTITY)
        require(all(type(x) is str and x.strip() == x and x for x in key), "invalid case key")
        require(key not in result, f"duplicate case {key}")
        result[key] = row
    return result


def number(record, field):
    value = record[field]
    require(type(value) is int and value >= 0, f"invalid {field}")
    return value


def check_holdout(rows):
    # One adjudicated summary per crate. Invalids never earn credit.
    require(set(rows) == set(CRATES), "missing or extra holdout crate")
    killed = survived = 0
    for crate, row in rows.items():
        k, s, eq, invalid, timeout = (number(row, f) for f in
                                     ("killed", "survived", "equivalent", "invalid", "timeout"))
        require(k + s + eq + invalid + timeout == 9 and timeout == 0, f"unresolved draws {crate}")
        require(k >= (7 if crate in {"n64", "rsp", "vr4300"} else 6), f"crate floor {crate}")
        killed += k
        survived += s
    require(killed * 100 >= 85 * (killed + survived), "holdout below 85%")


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


def measure(key, spec, row):
    gate, suite = key[:2]
    if gate in {"R1", "R2"} and suite in {"fill", "copy", "one-cycle", "transfer", "expanded"}:
        expected = spec["outputs"]
        require(type(expected) is dict and "rdram" in expected and
                (suite == "fill" or "tmem" in expected) and
                all(re.fullmatch("[0-9a-f]{64}", h) for h in expected.values())
                and row["outputs"] == expected, f"renderer output mismatch {key}")
    if gate == "T1" and (gate, suite, key[3]) in FLOORS:
        lo, hi = number(spec, "minimum"), number(spec, "maximum")
        require(lo <= number(row, "observed") <= hi, f"outside frozen timing band {key}")
    if (gate, suite) == ("D1", "restore"):
        check_restore(spec, row)
    if (gate, suite) == ("C1", "commercial"):
        require(number(row, "vi") > 100 and number(row, "sp") > 0 and number(row, "rdp") > 0
                and row["stall"] is False and number(row, "exception0") <= 1000000,
                f"commercial activity or clean-run failure {key}")
    if (gate, suite) == ("D1", "playback"):
        require(number(row, "polls") > 0 and number(row, "samples") > 0
                and number(row, "vi") > 0 and number(row, "distinct_frames") >= 2,
                f"no verified playback {key}")
    if (gate, suite) == ("P2", "theorem"):
        require(key[2] in {"M2", "M3", "M4", "M5"}, f"unknown milestone {key}")


def check_bundle(folder, pin, source):
    plan = (folder / "plan.json").read_bytes()
    require(sha256(plan).hexdigest() == pin, "reviewed plan digest differs")
    frozen = json.loads(plan, object_pairs_hook=unique)
    report = read(folder / "results.json")
    require(frozen["crates_sha256"] == report["crates_sha256"] == source, "wrong candidate")
    require(report["plan_sha256"] == pin, "results refer to another plan")
    expected, actual = index(frozen["cases"]), index(report["cases"])
    require(expected.keys() == actual.keys(), "missing, extra or relabeled cases")
    covered, blobs, cases = set(), set(), {}
    holdout, commercial = {}, {}
    for key, spec in expected.items():
        gate, suite, case, mode, oracle = key
        ids = spec["requirements"]
        require(type(ids) is list and ids and len(ids) == len(set(ids)) and
                all(REQUIRED.get(req) == gate for req in ids), f"wrong requirements {key}")
        covered.update(ids)
        cases.setdefault((gate, suite, mode), set()).add(case)
        row = actual[key]
        require(row["status"] == "pass" and row["crates_sha256"] == source, f"open case {key}")
        measure(key, spec, row)
        if (gate, suite, mode) == ("C1", "commercial", "default"):
            require(case not in commercial, "repeated title")
            commercial[case] = spec["stimulus"]
            if spec["stimulus"] == "stream":
                require(number(row, "polls") > 0 and number(row, "samples") > 0,
                        f"unconsumed input {case}")
        if (gate, suite, mode) == ("P1", "holdout", "proof"):
            require(case not in holdout, "duplicate holdout crate")
            holdout[case] = row
        for field in ("binary_sha256", "input_sha256"):
            require(spec[field] == row[field], f"{field} differs for {key}")
            blobs.add(row[field])
        blobs.add(row["evidence_sha256"])
    require(covered == set(REQUIRED), f"uncovered requirements {sorted(set(REQUIRED)-covered)}")
    check_holdout(holdout)
    require(cases.get(("P2", "theorem", "proof")) == {"M2", "M3", "M4", "M5"},
            "incomplete proof milestones")
    counts = Counter({k: len(v) for k, v in cases.items()})
    for key, minimum in FLOORS.items():
        require(counts[key] >= minimum, f"{key} has {counts[key]} cases, need {minimum}")
    for suite in ("platform", "vnull"):
        require(cases["G2", suite, "default"] == cases["G2", suite, "pipeline"],
                f"unpaired {suite} cases")
    require(Counter(commercial.values()) == {"stream": 62, "attract": 255},
            "wrong commercial manifest split")
    for name in blobs:
        check_blob(folder / "objects", name)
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

    check_wave4_replays(inspect)
    return gaps


def main():
    source = tree_digest(ROOT / "crates")
    print("Candidate", source)
    gaps = []
    try:
        gaps.extend(coverage(source))
        gaps.extend(timing_gaps())
    except (ValueError, OSError, KeyError, TypeError) as exc:
        gaps.append(f"G1 {exc}")
    folder, pin = os.getenv("RELEASE_BUNDLE"), os.getenv("PLAN_SHA256")
    if not folder or not pin:
        gaps.append("Supply RELEASE_BUNDLE and independently frozen PLAN_SHA256 for "
                    + ", ".join(sorted(set(REQUIRED.values()))))
    else:
        try:
            print("Matched cases", check_bundle(Path(folder), pin, source))
        except (ValueError, OSError, KeyError, TypeError) as exc:
            gaps.append(f"Evidence join failed: {exc}")
    for reason in gaps:
        print("OPEN", reason)
    if not gaps:
        print("Evidence ready for independent review. No automatic certification.")
    return int(bool(gaps))


if __name__ == "__main__":
    sys.exit(main())
