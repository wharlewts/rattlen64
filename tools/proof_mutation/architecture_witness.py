"""Run the four changed proof cases with and without the pinned executable edits."""
from concurrent.futures import ThreadPoolExecutor
import json

import n64_replay as replay
import mutate

EXPECTED = {"bus-E2": 512, "vi_ai-E3": 1, "n64-N1": 1, "n64-N3": 4096}


def observe(row):
    return replay.observe(row, "architecture_witness.rt", EXPECTED)


def main():
    plan = json.loads((mutate.HERE / "architecture-after.json").read_text())
    if mutate.digest(replay.ROOT) != plan["crates_sha256"]:
        raise ValueError("wrong source tree")
    rows = [r for r in plan["mutants"] if r["id"] in EXPECTED]
    if {r["id"] for r in rows} != EXPECTED.keys() or len(rows) != 4:
        raise ValueError("incomplete sample")
    base = observe(None)
    if base != EXPECTED:
        raise ValueError(f"unexpected control values {base}")
    with ThreadPoolExecutor(4) as pool:
        for row, output in zip(rows, pool.map(observe, rows), strict=True):
            key = row["id"]
            if output != base | {key: 0}:
                raise ValueError(f"unexpected mutant values {key} {output}")
            print(key, base[key], output[key])


if __name__ == "__main__":
    main()
