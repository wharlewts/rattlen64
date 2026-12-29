"""Classify every discrepant pipeline job using frozen logs and same-image warm archives."""
import argparse
from collections import Counter
from hashlib import sha256
import json

import log_review as log
from log_review import require
from campaign import model, restore
from phase_holdout import read

ARCHIVE = log.HERE.parents[1] / "docs/validation"
FILES = ("architecture-initial", "architecture-repeat", "architecture-restart", "hourly-visits",
         "hourly-earlyack", "hourly-progress", "hourly-terminal", "hourly-repeat", "hourly-repeat2",
         "hourly-swap")
PIN = "2f4d5032a22fa8de446549074f90120c2fb88dbe90c15142986eba023e3d68ce"
REVIEW = "0c2fd75c4e8291f866fa3db203b050fd99f962cdbb36b262554c121429c4e87c"
SIDES = ("overlap", "wait")


def history():
    files = [ARCHIVE / (name+".json") for name in FILES]
    hashes = [sha256(path.read_bytes()).hexdigest() for path in files]
    require(sha256("".join(hashes).encode()).hexdigest() == PIN, "archive set changed")
    return {name: read(path, h) for name, path, h in zip(FILES, files, hashes, strict=True)}


def samples(group, image, silent, archives):
    """Select only direct discovery matches. Reject variant reversal and inconsistent deltas."""
    result = []
    for name, data in archives.items():
        require(data["domain"] == "I_boot" and data["reset"] == "warm" and
                data["controller_inputs"] == "none" and data["memory_bytes"] == 8 << 20 and
                data["columns"] == ["case", "index", "model", "hardware"] and
                data["unique_nonces"] == 6*len(data["blocks"]), "archive scope")
        for label, block in data["blocks"].items():
            if image not in block["rom_sha256"]:
                continue
            require(block["group"] == group and len(set(block["rom_sha256"])) == len(block["rom_sha256"]) == 2 and
                    block["rom_sha256"][int(silent)] == image, "wrong archive image")
            runs = block["runs"]
            require(len(runs) == 6 and all(type(r["silent"]) is bool for r in runs) and
                    sum(r["silent"] is silent for r in runs) == 3,
                    "missing or mismatched observer")
            for i, r in enumerate(runs, 1):
                if r["silent"] is not silent:
                    continue
                key = r["digest"]
                changes = data["outputs"][key]
                require(len(changes) == r["unresolved"], "wrong archive unresolved count")
                result.append((f"{name}/{label}/{i}", restore(group, key, changes)))
    require(result, "no matching archive")
    return result


def lower_bound(expected, actual, key, errors):
    """Minimize disagreements over all model outputs consistent with first error and count."""
    keys = list(expected)
    i = keys.index(key)
    require(list(actual) == keys and 1 <= errors <= len(keys)-i, "inconsistent word vectors")
    prior = sum(expected[k] != actual[k] for k in keys[:i])
    first = int(expected[key] == actual[key])
    tail = sum(expected[k] != actual[k] for k in keys[i+1:])
    return prior + first + abs(tail - (errors-1))


def compare(expected, records, first, errors):
    key = tuple(map(int, first.split(".")))
    values = Counter(f"{r[key]:08x}" for _, r in records)
    label = "mixed" if len(values) > 1 else (
        "supported" if f"{expected[key]:08x}" in values else "contrary")
    return dict(status=label, samples=len(records), expected=f"{expected[key]:08x}",
                observed=values, floor=min(lower_bound(expected, r, key, errors) for _, r in records))


def classify(data, jobs, archives):
    log.summary(data, jobs)
    rows = []
    for name, vector in sorted(data["pipeline"].items()):
        if not vector[4]:
            continue
        group = log.profile(name)
        image = jobs[name]["image"]
        silent = "-silent-" in name
        warm = name.startswith("obs-")
        expected = model(group)
        records = samples(group, image, silent, archives) if warm else []
        sides = {}
        for i, side in enumerate(SIDES):
            n, errors, first = (vector[j+i] for j in (2, 4, 9))
            require(errors, "unpaired failure")
            item = dict(first=first, errors=errors, seen=n, unobserved=len(expected)-n)
            if warm:
                item.update(compare(expected, records, first, errors))
            else:
                item["status"] = "cutoff"
            sides[side] = item
        rows.append(dict(job=name, group=group, image=image, family=log.family(group),
                         warm=warm, silent=silent, sources=[label for label, _ in records], **sides))
    return rows


def summary(rows):
    expected = {(g, w, s) for g in log.IP2 | log.DP | log.AI for w in (0,1) for s in (0,1)}
    require(len(rows) == len(expected) == 80 and
            {(r["group"], r["warm"], r["silent"]) for r in rows} == expected,
            "missing or duplicate discrepant job")
    out = {}
    for side in SIDES:
        cold, warm = ([r[side] for r in rows if r["warm"] == w] for w in (False, True))
        out[side] = dict(cold_stops=len(cold), cold_unobserved=sum(r["unobserved"] for r in cold),
                         discoveries=len(warm), warm_errors=sum(r["errors"] for r in warm),
                         history=Counter(r["status"] for r in warm),
                         positive_floors=sum(r["floor"] > 0 for r in warm),
                         total_floor=sum(r["floor"] for r in warm),
                         samples=sum(r["samples"] for r in warm))
    return out


def pair(row, field):
    left, right = [str(row[s][field]) for s in SIDES]
    return left if left == right else left + " / " + right


def table(rows):
    mapping = {(r["group"], r["warm"], r["silent"]): r for r in rows}
    yield "| Schedule | Image | Cold stop | Unseen | Warm first | Misses | History | Runs | Floor |"
    yield "|---|---|---|---|---|---|---|---:|---|"
    for group, warm, silent in sorted(mapping):
        if not warm:
            continue
        a, b = [mapping[group, mode, silent] for mode in (False, True)]
        yield "| " + " | ".join([group[5:], "S" if silent else "N", pair(a,"first"),
                                  pair(a,"unobserved"), pair(b,"first"), pair(b,"errors"),
                                  pair(b,"status"), pair(b,"samples"), pair(b,"floor")]) + " |"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--format", choices=("summary", "rows", "table"), default="summary")
    mode = cli.parse_args().format
    rows = classify(read(log.REVIEW, REVIEW), log.ledger(), history())
    result = summary(rows)
    if mode == "table":
        print("\n".join(table(rows)))
    else:
        print(json.dumps(rows if mode == "rows" else result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
