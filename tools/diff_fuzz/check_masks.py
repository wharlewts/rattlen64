"""Validate a complete release run against the fixed three-track inventory."""
import argparse
import csv
import json
from pathlib import Path

SEEDS = {"rsp_vu": 0x52535001, "cop1_fpu": 0x46505502, "vr4300_cpu": 0x43505503}


def inventory():
    counts = {key: {} for key in SEEDS}
    with Path(__file__).with_name("release_counts.csv").open() as stream:
        for track, op, count in list(csv.reader(stream))[1:]:
            if op in counts[track] or int(count) <= 0:
                raise ValueError(f"invalid inventory entry {track}/{op}")
            counts[track][op] = int(count)
    return counts


def check_counts(row, field, expected, label):
    for k, n in [(field, expected), ("passed", expected), ("mismatches", 0)]:
        if type(row[k]) is not int or row[k] != n:
            raise ValueError(f"{label} {k} expected {n}, got {row[k]}")


def validate(reports):
    counts = inventory()
    total = sum(sum(track.values()) for track in counts.values())
    seen = set()
    for report in reports:
        mask = report["seed_xor"]
        if type(mask) is not int or mask not in range(64) or mask in seen:
            raise ValueError(f"unexpected or duplicate mask {mask}")
        seen.add(mask)
        if report["seeds"] != {k: seed ^ mask for k, seed in SEEDS.items()}:
            raise ValueError(f"wrong seeds for mask {mask}")
        if report["rsp_per_op"] != 3000 or report["tracks"].keys() != counts.keys():
            raise ValueError(f"unexpected run configuration for mask {mask}")
        for key, expected in counts.items():
            row = report["tracks"][key]
            label = f"{mask}/{key}"
            if row["track"] != key or row["minimal_reproducers"] != {}:
                raise ValueError(f"bad track or unresolved failures in {label}")
            check_counts(row, "vectors_tested", sum(expected.values()), label)
            if row["per_opcode"].keys() != expected.keys():
                raise ValueError(f"opcode inventory changed in {label}")
            for op, count in expected.items():
                check_counts(row["per_opcode"][op], "tested", count, f"{label}/{op}")
        summary = {k: report["total_" + k] for k in ("vectors_tested", "passed", "mismatches")}
        check_counts(summary, "vectors_tested", total, str(mask))
    missing = set(range(64)) - seen
    if missing:
        raise ValueError(f"missing masks {sorted(missing)}")
    return total * len(seen)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    args = parser.parse_args()
    total = validate(json.loads(p.read_bytes()) for p in args.reports)
    print(f"64 masks, {total} vectors, zero mismatches")
