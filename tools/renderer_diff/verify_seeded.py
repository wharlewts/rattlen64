"""Run the seeded replay gate or compare a fresh run with an exact saved receipt."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import check_seeded_cli
import loads
import seeded
import upstream_fill

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools/verify_cleanroom"))
from replay_core import tree_digest


def identity(runner):
    inputs = ["replay/Rattle.json", "replay/src/main.rt", "check_seeded_cli.py",
              "seeded.py", "loads.py", "upstream_fill.py", "verify_seeded.py",
              "upstream-fill.json", "upstream-texture.json", "upstream-loads.json"]
    return dict(crates_sha256=tree_digest(ROOT / "crates"),
                runner_sha256=sha256(runner.read_bytes()).hexdigest(),
                inputs={name: sha256((HERE / name).read_bytes()).hexdigest() for name in inputs})


def compare(receipt, observed):
    # Canonical JSON also distinguishes true from 1 and 1 from 1.0.
    if json.dumps(receipt, sort_keys=True) != json.dumps(observed, sort_keys=True):
        raise ValueError("seeded replay receipt differs from the current run")


def replay(runner, cases):
    before = identity(runner)
    check_seeded_cli.check(runner)
    fill = upstream_fill.replay(runner, upstream_fill.FIXTURES, None)
    texture = seeded.replay(runner, cases)
    transfers = loads.replay(runner)
    if any(r["runner_sha256"] != before["runner_sha256"] for r in (fill, texture, transfers)):
        raise ValueError("runner changed during replay")
    expected = {f"{suite}-{i}" for suite in upstream_fill.SUITES for i in range(4)}
    if fill["totals"] != {"pass": 20} or {r["case"] for r in fill["results"]} != expected:
        raise ValueError("incomplete or failing fill suite")
    families = Counter(row["family"] for row in texture["cases"] if row["passed"])
    if families != {"copy": 4, "1cycle-textured": 4}:
        raise ValueError("incomplete or failing textured suite")
    if transfers["passed"] != 84 or transfers["failed"]:
        raise ValueError("incomplete or failing texture transfers")
    if identity(runner) != before:
        raise ValueError("replay inputs changed during verification")
    return dict(identity=before, fill=fill, texture=texture, transfers=transfers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("cases", type=Path)
    parser.add_argument("--check", type=Path, help="require exact equality with an earlier run")
    args = parser.parse_args()
    observed = replay(args.runner.resolve(), args.cases)
    if args.check:
        compare(json.loads(args.check.read_text()), observed)
        print("Seeded replay receipt verified")
    else:
        print(json.dumps(observed, indent=2))
