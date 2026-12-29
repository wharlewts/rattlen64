"""Enumerate the e811936 RDP/VI holdout and relocate it to 6efac93.

Only the frozen candidate sources, ten prior plans and operator generator
participate in selection. No result files, mutation runs or proofs are read.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import mutate
from replay_sample import relocate, site

BEFORE = "1e8f4de9f9e4e02d2c4bed14bf28b07fc50199a6d272b60a0d7f25bc0a03acde"
AFTER = "bbf5e9833d487b22ceefd51fd35a2c8a70ab9dbc19201df5ea3c9628db42ef23"
BEFORE_FILE = "new-holdout-before.json"
AFTER_FILE = "new-holdout-after.json"
# Exactly the plan files published by e811936, independent of later additions.
PRIOR = (
    "architecture-after.json", "architecture-before.json", "baseline-mutants.json",
    "fetch-mutants.json", "fetch-rerun-mutants.json", "held-after.json", "held-before.json",
    "hourly-held.json", "lw-sw-mutants.json", "rerun-mutants.json",
)
PRIOR_SHA256 = "7abadaa67c2b9e79373651785a87d634f2d2457eaa02b050dbe78ab7a82047f6"
TARGETS = {
    "rdp/src/cmd.rt": ("exec_command", "step_one_cmd"),
    "rdp/src/lib.rt": ("new",),
    "rdp/src/mmio.rt": ("write_dpc_status",),
    "vi_ai/src/vi.rt": ("step_vi", "vi_next_field", "vi_cycles_per_halfline"),
    "vi_ai/src/coverage.rt": ("coverage_byte",),
}


def statement(row):
    # Disallow every operator at a previously seen source line, even if the
    # old plan used another operator, line number, annotation or edit ID.
    return row["file"], row["function"], row["before"]


def prior_statements(directory=mutate.HERE):
    digest = hashlib.sha256()
    blocked = set()
    for name in PRIOR:
        data = (directory / name).read_bytes()
        digest.update(name.encode() + b"\0" + data + b"\0")
        blocked.update(map(statement, json.loads(data)["mutants"]))
    if digest.hexdigest() != PRIOR_SHA256:
        raise ValueError("prior plans differ from e811936")
    return blocked


def generate(original):
    if mutate.digest(original) != BEFORE:
        raise ValueError("expected e811936 crates")
    blocked = prior_statements()
    seen = set()
    rows = []
    for crate in ("rdp", "vi_ai"):
        for _, row in mutate.candidates(original, crate):
            if row["function"] not in TARGETS.get(row["file"], ()):
                continue
            key = statement(row)
            if key in blocked:
                continue
            identity = site(original, row)
            edit = (*key, row["after"])
            if not identity or identity[0] != row["function"] or edit in seen:
                raise ValueError("invalid body location or duplicate edit")
            seen.add(edit)
            rows.append(dict(id=f"new-{len(rows)+1:03d}", **row))
    if len(rows) != 71 or len(set(map(statement, rows))) != 55:
        raise ValueError("unexpected frozen pool size")
    return dict(crates_sha256=BEFORE, mutants=rows)


def encode(plan):
    return json.dumps(plan, indent=1) + "\n"


def write_plans(original, current, output):
    before = encode(generate(original))
    if mutate.digest(current) != AFTER:
        raise ValueError("expected 6efac93 crates")
    # Relocate by statement offset in an identical function body. Do not
    # resample against newer contracts or use a preexisting output plan.
    with tempfile.TemporaryDirectory() as tmp:
        plan = Path(tmp) / BEFORE_FILE
        plan.write_text(before)
        after = encode(relocate(original, current, plan))
    output.mkdir(parents=True, exist_ok=True)
    (output / BEFORE_FILE).write_text(before)
    (output / AFTER_FILE).write_text(after)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_plans(args.original, args.current, args.output)
    print("71 edits across 55 source statements")
