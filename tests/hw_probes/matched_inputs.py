"""Replay current discovery pairs in warm model mode with recorded lab inputs.

Read the same private CSV as campaign.py. No device access. Never reuse
these inputs for physical capture. Only reduced rows go to stdout.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import sys
import tempfile

from audit_pair import digest, read, require
from campaign import collect
import run


def replay(runner, label, number, group, sample, image_hash, record):
    path = Path(record["capture"])
    identity = read(path / "manifest.json")
    suffix = "-silent" if sample["silent"] else ""
    profile = group + suffix
    require(identity["profile"] == profile and identity["rom_sha256"] == image_hash,
            "capture order or ROM identity changed")
    nonce = int(identity["nonce"], 16)
    digests = []
    steps = []
    for mode in (False, True):
        with tempfile.TemporaryDirectory() as name:
            out = Path(name)
            rows = run.run(runner, group, suffix, out, nonce, pipeline=mode,
                           images=Path(record["bundle"]), warm=True, discovery=True)
            info = read(out / (profile + ".json"))
            require(info["rom_sha256"] == image_hash, "model image changed")
            measured = digest(b"".join(r[6].to_bytes(4, "big") for r in rows))
            digests.append(measured)
            steps.append(info["steps"])
    require(digests[0] == digests[1], "model modes differ")
    require((sample["digest"] == digests[0]) == (sample["unresolved"] == 0),
            "disagreement between replay and original audit")
    return [label, number, *steps, digests[0], sample["unresolved"]]


def compare(runner, records, workers):
    report = collect(records)
    groups = {}
    for row in records:
        groups.setdefault(row["block"], []).append(row)
    tasks = []
    for label, block in report["blocks"].items():
        for number, (record, sample) in enumerate(zip(groups[label], block["runs"], strict=True), 1):
            image_hash = block["rom_sha256"][int(sample["silent"])]
            tasks.append((runner, label, number, block["group"], sample, image_hash, record))
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(lambda args: replay(*args), tasks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    with args.inventory.open(newline="") as stream:
        rows = compare(args.runner.resolve(strict=True), list(csv.DictReader(stream)), args.workers)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["block", "run", "default_steps", "pipeline_steps", "model_words_sha256", "unresolved"])
    writer.writerows(rows)
    raise SystemExit(int(any(row[-1] for row in rows)))
