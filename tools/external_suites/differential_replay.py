"""Check every output word against a pinned cold or experimental warm replay."""
import argparse
import csv
import hashlib
from pathlib import Path
import struct

from timer_prefix import TIMER_RECORDS, replay


def schema(case):
    if case == 2000:
        return TIMER_RECORDS
    if case not in (310, 313, 317):
        raise ValueError("unrecognized COP2 case")
    return tuple((301, i, value) for i, value in enumerate((32, 1, 1, 0))) + tuple(
        (case, i, 0) for i in range(4)
    )


def digest(rows):
    return hashlib.sha256(b"".join(struct.pack(">II", *row) for row in rows)).hexdigest()


def check(runner, root, table, warm):
    seen = set()
    changed = []
    for row in csv.DictReader(table):
        key = row["layout"]
        if key in seen:
            raise ValueError("duplicate layout")
        seen.add(key)
        case = int(row["case"])
        filename = "next_order" if case == 2000 else "cop2-" + key
        for mode in ("default", "pipeline"):
            result = replay(
                runner, root / key / (filename + ".z64"), row["rom_sha256"],
                mode == "pipeline", False, warm=warm, records=schema(case)
            )
            field = ("warm_" if warm else "cold_") + mode
            if digest(result) != row[field]:
                changed.append((key, field, digest(result)))
    if not seen:
        raise ValueError("empty manifest")
    return changed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("images", type=Path)
    parser.add_argument("table", type=argparse.FileType("r"))
    parser.add_argument("--warm", action="store_true")
    args = parser.parse_args()
    changes = check(args.runner.resolve(), args.images, args.table, args.warm)
    for item in changes:
        print(*item)
    print(len(changes), "changed replays")
    raise SystemExit(int(bool(changes)))
