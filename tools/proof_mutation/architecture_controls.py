"""Hold out every remaining operator candidate in the nine changed functions.

The ranges identify the two methods named write in the pinned source.
Exclude whole source lines sampled earlier, including other operators
on those lines. No outcome information is read by this generator.
"""
import argparse
import json
from pathlib import Path

import mutate
from replay_sample import relocate


def selected(row):
    file, name = row["file"], row["function"]
    if file == "bus/src/regs.rt":
        return name in ("write_mode", "write_mask") or (
            name == "write" and (row["line"] < 167 or 373 <= row["line"] < 446))
    if file == "n64/src/ports.rt":
        return name in ("tick_si", "pi_write_blocked")
    if file == "vi_ai/src/ai.rt":
        return name in ("ai_drain_active_slot", "enqueue", "step_ai")
    return False


def generate(original):
    plan = json.loads((mutate.HERE / "architecture-before.json").read_text())
    if mutate.digest(original) != plan["crates_sha256"]:
        raise ValueError("expected the pinned 7f37854 tree")
    blocked = {(r["file"], r["line"]) for r in plan["mutants"]}
    rows = []
    for crate in ("bus", "n64", "vi_ai"):
        for _, row in mutate.candidates(original, crate):
            if selected(row) and (row["file"], row["line"]) not in blocked:
                rows.append(dict(id=f"held-{len(rows)+1:03d}", **row))
    return dict(crates_sha256=plan["crates_sha256"], mutants=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    before = args.out / "held-before.json"
    before.write_text(json.dumps(generate(args.original), indent=1) + "\n")
    after = relocate(args.original, args.current, before)
    (args.out / "held-after.json").write_text(json.dumps(after, indent=1) + "\n")
    print(len(after["mutants"]), "held-out edits")
