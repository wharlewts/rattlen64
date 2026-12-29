"""Score four explicit SI fixtures with the original image and lab nonce, offline."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_pair import digest, read, require
import campaign
import marker_study
import run

FIXTURES = (None, "pak", "sticky", "both")


def predictions(group, fixture):
    module = run.SI_PROFILES[group]
    return {k: module.predicted(*k, w, fixture) for k, w in campaign.model(group).items()}


def replay(runner, record, group, sample, image_hash, fixture):
    manifest = read(Path(record["capture"]) / "manifest.json")
    suffix = "-silent" if sample["silent"] else ""
    profile = group + suffix
    require(manifest["rom_sha256"] == image_hash and manifest["profile"] == profile,
            "capture identity changed")
    expected = predictions(group, fixture)
    meta = dict(digest=digest(b"".join(w.to_bytes(4, "big") for w in expected.values())))
    for pipeline in (False, True):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            rows = run.run(runner, group, suffix, out, int(manifest["nonce"], 16),
                           pipeline, Path(record["bundle"]), True, True, fixture)
            log = read(out / (profile + ".json"))
            observed = {(r[1], r[2]): r[6] for r in rows}
            require(log["rom_sha256"] == image_hash and observed == expected, "fixture prediction changed")
            meta["pipeline_steps" if pipeline else "default_steps"] = log["steps"]
    return meta


def compare(records, runner, workers):
    report = campaign.collect(records)
    report.update(controller_inputs="neutral channel 0, accessory response measured",
                  runner_sha256=sha256(runner.read_bytes()).hexdigest(),
                  order=[r["block"] for r in records])
    report["markers"] = marker_study.score(records, report)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        tasks = []
        for label, block in report["blocks"].items():
            group = block["group"]
            selected = [r for r in records if r["block"] == label]
            for record, sample in zip(selected, block["runs"], strict=True):
                words = campaign.restore(group, sample["digest"], report["outputs"][sample["digest"]])
                image_hash = block["rom_sha256"][int(sample["silent"])]
                sample["fixtures"] = {}
                for fixture in FIXTURES:
                    task = pool.submit(replay, runner, record, group, sample, image_hash, fixture)
                    errors = sum(words[k] != val for k, val in predictions(group, fixture).items())
                    tasks.append((sample, fixture or "default", task, errors))
        for sample, key, task, errors in tasks:
            sample["fixtures"][key] = task.result() | dict(errors=errors)
    return report


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 17), default=4)
    args = parser.parse_args()
    with args.inventory.open(newline="") as stream:
        data = compare(list(csv.DictReader(stream)), args.runner.resolve(), args.workers)
    print(json.dumps(data, indent=1))
    raise SystemExit(int(any(r["unresolved"] for b in data["blocks"].values() for r in b["runs"])))
