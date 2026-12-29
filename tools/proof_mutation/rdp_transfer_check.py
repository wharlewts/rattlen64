"""Validate transfer-panel source relocation, witnesses and proof coverage before scoring."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import mutate
import rdp_transfer as panel

PLAN_SHA = "db88ab4b537f21f377d2d494556cc931585c57e0bfb38bdb192a1f42a60c9edd"
HERE = Path(__file__).resolve().parent


def release():
    data = (HERE / "rdp-transfer-release.json").read_bytes()
    if sha256(data).hexdigest() != PLAN_SHA:
        raise ValueError("different release panel")
    return json.loads(data)


def relocation(plan):
    frozen = release()
    if plan["panel_sha256"] != frozen["panel_sha256"] or panel.FINGERPRINT != frozen["panel_sha256"]:
        raise ValueError("different edit panel")
    for old, new in zip(frozen["mutants"], plan["mutants"], strict=True):
        if type(new["line"]) is not int or new["line"] <= 0 or new != {**old, "line": new["line"]}:
            raise ValueError("different operator or statement")


def check_witness(plan, report):
    changes = {r["id"]: panel.expected_changes(i) for i, r in enumerate(plan["mutants"], 1)}
    expected = dict(panel_sha256=panel.FINGERPRINT, crates_sha256=plan["crates_sha256"],
                    witness_sha256=sha256((HERE / "rdp_transfer.rt").read_bytes()).hexdigest(),
                    base=panel.CONTROL, changes=changes)
    if json.dumps(expected, sort_keys=True) != json.dumps(report, sort_keys=True):
        raise ValueError("wrong source identity or behavioral observations")


def check_run(path, baseline):
    plan = json.loads((path / "plan.json").read_bytes())
    relocation(plan)
    if baseline and plan != release():
        raise ValueError("wrong baseline tree")
    check_witness(plan, json.loads((path / "witness.json").read_bytes()))
    lines = (path / "results.jsonl").read_text().splitlines()
    rows = mutate.checked_results(plan, lines)
    for key in ("base-n64", "base-history"):
        if rows.pop(key)["verdict"] != "survived":
            raise ValueError("unmodified proof failure")
    details = {key: dict(own=mutate.verdict(row["own"]), final=row["verdict"])
               for key, row in sorted(rows.items())}
    outcomes = Counter(row["final"] for row in details.values())
    return dict(crates_sha256=plan["crates_sha256"], results=details, counts=outcomes,
                unresolved=len(details) - outcomes["killed"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    before = check_run(args.release, True)
    after = check_run(args.candidate, False)
    if before["crates_sha256"] == after["crates_sha256"]:
        raise ValueError("identical trees")
    transitions = Counter((before["results"][k]["final"], v["final"]) for k, v in after["results"].items())
    print(json.dumps(dict(panel_sha256=panel.FINGERPRINT, release=before, candidate=after,
                          transitions={" to ".join(k): v for k, v in sorted(transitions.items())}), indent=2))


if __name__ == "__main__":
    main()
