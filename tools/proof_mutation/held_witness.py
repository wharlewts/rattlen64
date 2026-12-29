"""Collect explicit output deltas for the surviving held-out edits."""
from concurrent.futures import ThreadPoolExecutor
import json
import mutate
import n64_replay as replay

EXPECTED = {
    "bus-repeat": 129, "bus-clear": 0, "bus-set": 256,
    "vi_ai-partial-address": 8196, "vi_ai-partial-length": 4, "vi_ai-partial-bytes": 4,
    "vi_ai-promoted-address": 12288, "vi_ai-promoted-length": 16,
    "vi_ai-promoted-bytes": 8, "vi_ai-completed": 1, "vi_ai-latched": 1,
}


def observe(row):
    return replay.observe(row, "held_witness.rt", EXPECTED)


def main():
    plan = json.loads((mutate.HERE / "held-after.json").read_text())
    if mutate.digest(replay.ROOT) != plan["crates_sha256"]:
        raise ValueError("wrong source tree")
    lines = (mutate.HERE / "held-after.jsonl").read_text().splitlines()
    proof = mutate.checked_results(plan, lines)
    rows = [r for r in plan["mutants"] if proof[r["id"]]["verdict"] == "survived"]
    base = observe(None)
    if base != EXPECTED:
        raise ValueError(f"unexpected control values {base}")
    changes = {}
    with ThreadPoolExecutor(4) as pool:
        for row, output in zip(rows, pool.map(observe, rows), strict=True):
            changes[row["id"]] = {k: v for k, v in output.items() if v != base[k]}
    print(json.dumps(dict(base=base, changes=changes), indent=2))


if __name__ == "__main__":
    main()
