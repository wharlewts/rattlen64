"""Score each warm reset against three fixed experimental runners, offline."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import tempfile

from audit_pair import digest, read, require
from campaign import apply_changes, collect, model, restore
from candidate import decode_candidate
import margin_ip2
import run
import tail_ip2


def replay(item):
    runner, record, silent, expected_hash = item
    identity = read(Path(record["capture"]) / "manifest.json")
    suffix = "-silent" if silent else ""
    group = record["group"]
    profile = group + suffix
    require(identity["profile"] == profile and identity["rom_sha256"] == expected_hash,
            "capture identity changed")
    nonce = int(identity["nonce"], 16)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        try:
            run.run(runner, group, suffix, out, nonce, pipeline=True, images=Path(record["bundle"]),
                    warm=True, discovery=True)
        except ValueError as exc:
            if not str(exc).startswith("model disagrees with prediction at "):
                raise
        meta = read(out / (profile + ".json"))
        require(meta["rom_sha256"] == expected_hash, "image changed")
        steps, rows = decode_candidate(group, nonce, (out / (profile + ".log")).read_bytes(), silent)
    return steps, [list(r[1:3]) + [r[7], r[6]] for r in rows if r[6] != r[7]]


def scores(actual, candidates):
    require(len(candidates) == 3 and all(c.keys() == actual.keys() for c in candidates),
            "expected three complete predictions")
    misses = [{k for k in actual if actual[k] != c[k]} for c in candidates]
    return dict(errors=[len(s) for s in misses], best_fixed=min(map(len, misses)),
                outside_union=len(set.intersection(*misses)))


def evaluate(records, runners, workers):
    # Different case IDs may encode identical output words. Scope deltas by group.
    labels = [r["block"] for r in records]
    nonces = {read(Path(r["capture"]) / "manifest.json")["nonce"] for r in records}
    require(len(records) == len(nonces) > 0, "missing or duplicated nonce")
    tasks, rows, predictions = [], [], {}
    for label in dict.fromkeys(labels):
        subset = [r for r in records if r["block"] == label]
        report = collect(subset)
        block = report["blocks"][label]
        for rec, sample in zip(subset, block["runs"], strict=True):
            silent = sample["silent"]
            image = block["rom_sha256"][int(silent)]
            tasks.extend((runner, rec, silent, image) for runner in runners)
            rows.append((rec, sample, image, report["outputs"][sample["digest"]]))
    output = []
    with ThreadPoolExecutor(workers) as pool:
        results = iter(pool.map(replay, tasks))
        for rec, sample, image, delta in rows:
            group, key = rec["group"], sample["digest"]
            actual = restore(group, key, delta)
            steps, ids, candidates = [], [], []
            for _ in runners:
                count, changes = next(results)
                signature = digest(json.dumps(changes, separators=(",", ":")).encode())
                predictions[signature] = changes
                words = model(group)
                apply_changes(words, changes)
                steps.append(count)
                ids.append(signature)
                candidates.append(words)
            output.append(dict(block=rec["block"], image=image, digest=key, steps=steps,
                               predictions=ids, immediate=sample["unresolved"],
                               **scores(actual, candidates)))
    return dict(runners=[digest(r.read_bytes()) for r in runners], predictions=predictions, runs=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("runners", nargs=3, type=Path, help="warm runners in phase order 0, 3, 6")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    with margin_ip2.registered(), tail_ip2.registered(), args.inventory.open(newline="") as src:
        report = evaluate(list(csv.DictReader(src)), [r.resolve() for r in args.runners], args.workers)
    print(json.dumps(report, indent=1))
