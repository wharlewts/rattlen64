"""Reconcile all calibration ties without using later comparisons to select a winner."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import dp_fit
import dp_score as judge
from log_review import HERE, require

PATCH = HERE/"dp-retirement.patch"
GRID = HERE/"dp-retirement"/"grid.json"
PIPE = "crates/n64/src/rdp_ops.rt"


def selected():
    data = dp_fit.fit(json.loads(dp_fit.ARCHIVE.read_bytes()))
    return data["tied"]


def name(order, row):
    burst, depth, start, cost = row
    require((burst, depth) == (2,26), "unexpected burst or capacity")
    return f"{order}-{start}-{cost}"


def materialize(path, row):
    """Apply after tandem and lane, with drain before lane on the wait-first tree."""
    require(tuple(row) in selected(), "parameters outside calibration set")
    subprocess.run(["git", "apply", PATCH], cwd=path, check=True)
    src = (path/PIPE).read_text()
    for key, initial, value in (("STARTUP", 23, row[2]), ("SERVICE", 42, row[3])):
        prefix = "const "+key+": u8 = "
        require(src.count(f"{prefix}{initial};") == 1, "unexpected parameter")
        src = src.replace(f"{prefix}{initial};", f"{prefix}{value};")
    (path/PIPE).write_text(src)


def hashes():
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in (PATCH, dp_fit.ARCHIVE)}


def build(root, ties):
    entries = {}
    for order in dp_fit.ORDER:
        for row in ties:
            key = name(order, row)
            entries[key] = judge.build(root/key)
    return dict(sources=hashes(), entries=entries)


def evaluate(doc, ties):
    require(doc["sources"] == hashes(), "source mismatch")
    entries = doc["entries"]
    require(set(entries) == {name(o,r) for o in dp_fit.ORDER for r in ties}
            and len(set(e["runner"] for e in entries.values())) == len(entries), "runner inventory")
    results = {}
    for order in dp_fit.ORDER:
        parent = judge.score(judge.baseline(order))
        for row in ties:
            key = name(order,row)
            current = judge.score(entries[key])
            scores = current["total"]
            changes = judge.transitions(parent, current)
            checks = judge.regression_checks(parent, current)
            results[key] = dict(primary=row == ties[0], errors=scores["misses"],
                                joint=scores["joint_misses"], steps=sum(
                                    r["steps"] for r in entries[key]["records"].values()),
                                calibration=current["panels"]["terminal-70"]["misses"],
                                checks=checks, changes=changes)
    return results


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--build", type=Path)
    group.add_argument("--materialize", type=Path)
    parser.add_argument("--parameters", nargs=4, type=int, metavar=("GROUP","DEPTH","START","SERVICE"))
    args = parser.parse_args()
    if args.materialize:
        if args.parameters is None:
            parser.error("--materialize needs --parameters")
        materialize(args.materialize, args.parameters)
    else:
        ties = selected()
        report = build(args.build, ties) if args.build else json.loads(GRID.read_bytes())
        result = evaluate(report, ties)
        print(json.dumps(report if args.build else result, sort_keys=True, separators=(",",":")))
