"""Reduce private discovery captures into a shareable, lossless word inventory.

Input CSV columns: block,group,bundle,capture in actual dispatch order.
Each block contains three normal and three silent runs of one group.
Paths point at private evidence. Only differences from the model, hashes
and test metadata are exported. Drift is always an unresolved result.
"""
import argparse
import csv
import json
from pathlib import Path

from audit_pair import audit, digest, read, require
from physical import cases
from run import EXPECTED


def model(group):
    ids = [(r["id"], r["index"]) for r in cases(group)]
    return {key: EXPECTED[key] for key in ids}


def apply_changes(words, changes):
    seen = set()
    for cid, index, before, after in changes:
        row = cid, index
        require(row not in seen and row in words and words[row] == before,
                "duplicate or unexpected prediction")
        require(type(after) is int and 0 <= after < 2**32 and after != before,
                "invalid difference")
        words[row] = after
        seen.add(row)


def restore(group, key, changes, original_predictions=()):
    """Apply the archived prediction delta before evaluating a historical run."""
    words = model(group)
    apply_changes(words, original_predictions)
    apply_changes(words, changes)
    packed = b"".join(word.to_bytes(4, "big") for word in words.values())
    require(digest(packed) == key, "invalid measurement digest")
    return words


def block_summary(group, bundle, paths, used, outputs):
    # audit_pair expects grouped variants. Restore acquisition order afterwards.
    names = [read(p / "manifest.json")["profile"] for p in paths]
    indices = sorted(range(len(paths)), key=names.__getitem__)
    result = audit(bundle, group, "warm", [paths[i] for i in indices], used, diagnose=True)
    require(result["discovery"], "discovery captures required")
    samples = result.get("runs", [result]*6)
    runs = [None]*6
    for i, sample, frame in zip(indices, samples, result["frames"], strict=True):
        identity = read(paths[i] / "manifest.json")
        key = sample["digest"]
        delta = [[d[k] for k in ("id", "index", "model", "hardware")]
                 for d in sample["differences"]]
        require(outputs.setdefault(key, delta) == delta, "inconsistent delta")
        require(len(restore(group, key, delta)) == sample["records"], "count mismatch")
        runs[i] = dict(silent=names[i].endswith("-silent"), frame=frame,
                       digest=key, unresolved=len(delta))
    return dict(group=group, rom_sha256=result["hashes"], runs=runs,
                capture_commit=identity["commit"], capture_diff=identity["diff_sha256"],
                varying=[[d["id"], d["index"]] for d in result.get("varying", [])])


def collect(rows):
    by_block = {}
    for row in rows:
        by_block.setdefault(row["block"], []).append(row)
    require(by_block, "empty campaign")
    blocks, outputs, used = {}, {}, set()
    for label, records in by_block.items():
        (group, bundle), = {(r["group"], Path(r["bundle"])) for r in records}
        paths = [Path(r["capture"]) for r in records]
        blocks[label] = block_summary(group, bundle, paths, used, outputs)
    return dict(domain="I_boot", reset="warm", memory_bytes=8 << 20,
                unique_nonces=len(used), blocks=blocks,
                columns=["case", "index", "model", "hardware"], outputs=outputs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    options = parser.parse_args()
    with options.inventory.open(newline="") as stream:
        report = collect(csv.DictReader(stream))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(any(report["outputs"].values())))
