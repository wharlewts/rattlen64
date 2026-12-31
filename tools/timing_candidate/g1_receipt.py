"""Bind one directed run to its reconstructed timing source, plan and diagnostics."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import g1_panel

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "verify_cleanroom"))
from replay_core import tree_digest

VARIANTS = ("overlap", "overlap-lane", "wait", "wait-lane")


def decode(data):
    return json.loads(data, object_pairs_hook=g1_panel.unique)


def inspect_results(plan, lines, plan_sha256):
    # Check coverage before separating genuine negative observations from kills.
    rows = g1_panel.mutate.checked_results(plan, lines, plan_sha256=plan_sha256)
    gaps = {}
    for edit in plan["mutants"]:
        key = edit["id"]
        row = rows[key]
        if row["verdict"] == "killed":
            continue
        own = row["own"]
        if (set(row) != {"id", "own", "verdict", "binding"}
                or type(own.get("seconds")) not in (int, float)
                or not math.isfinite(own["seconds"]) or own["seconds"] < 0
                or type(own["errors"]) is not list
                or not all(isinstance(e, str) for e in own["errors"])):
            raise ValueError(f"malformed negative result {key}")
        if row["verdict"] == "timeout":
            if set(own) != {"rc", "seconds", "errors"} or own["errors"] != ["timeout"]:
                raise ValueError(f"malformed timeout {key}")
        elif (set(own) != {"rc", "seconds", "errors", "goals"} or type(own["rc"]) is not int
              or type(own["goals"]) is not list or not all(isinstance(g, str) for g in own["goals"])
              or (row["verdict"] == "survived" and (own["errors"] or own["goals"]))):
            raise ValueError(f"malformed proof job {key}")
        gaps[key] = row["verdict"]
    # The full plan has already been matched, including every negative observation.
    # Apply the identical strict diagnostic checks to both controls and every claimed kill.
    targets = [m for m in plan["mutants"] if m["id"] not in gaps]
    g1_panel.check_positive(targets, {k: v for k, v in rows.items() if k not in gaps})
    return gaps


def summary(name, tree, manifest, raw):
    plan = g1_panel.plan(tree)
    if json.dumps(decode(manifest), sort_keys=True) != json.dumps(plan, sort_keys=True):
        raise ValueError(f"{name} directed source or plan differs")
    gaps = inspect_results(plan, raw.splitlines(), sha256(manifest).hexdigest())
    return dict(variant=name, tree=tree_digest(tree), crates_sha256=plan["crates_sha256"],
                edits_sha256=g1_panel.EDITS_SHA256, plan_sha256=sha256(manifest).hexdigest(),
                results_sha256=sha256(raw).hexdigest(), controls=2,
                killed=len(plan["mutants"]) - len(gaps), unresolved=gaps)


def verify(name, tree, folder):
    run = folder / name
    if not run.is_dir() or {p.name for p in run.iterdir()} != {
            "plan.json", "results.jsonl", "receipt.json"}:
        raise ValueError(f"{name} missing or unexpected directed timing evidence")
    receipt = decode((run / "receipt.json").read_bytes())
    actual = summary(name, tree, (run / "plan.json").read_bytes(),
                     (run / "results.jsonl").read_bytes())
    if json.dumps(actual, sort_keys=True) != json.dumps(receipt, sort_keys=True):
        raise ValueError(f"{name} directed timing receipt differs")
    return actual


def capture(name, tree, manifest, raw, folder):
    receipt = summary(name, tree, manifest, raw)
    run = folder / name
    run.mkdir(parents=True)
    (run / "plan.json").write_bytes(manifest)
    (run / "results.jsonl").write_bytes(raw)
    (run / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return verify(name, tree, folder)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("variant", choices=VARIANTS)
    cli.add_argument("crates", type=Path)
    cli.add_argument("plan", type=Path)
    cli.add_argument("results", type=Path)
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    print(json.dumps(capture(args.variant, args.crates, args.plan.read_bytes(),
                             args.results.read_bytes(), args.out), sort_keys=True))
