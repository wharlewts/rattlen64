"""Compare fixed-input logs before and after RDP annotations across four builds."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from log_review import HERE, inventory, ledger, require, session

ARCHIVE = HERE/"rdp-replay.json"
NAMES = ("baseline", "final", "final-overlap-lane", "final-wait-lane")


def build(root):
    jobs = ledger()
    common, versions, logs = None, {}, {}
    for name, variant in zip(NAMES, ("release", "release", "framed", "drain"), strict=True):
        folder = root/("matrix-"+name)
        raw = (folder/"hashes").read_bytes()
        runners = [line.split()[0] for line in raw.decode().splitlines()]
        counts, inputs = inventory(folder, jobs, sha256(raw).hexdigest())
        if common is None:
            common = inputs
        require(inputs == common and all(0 < t < 2**64 for t in inputs.values()), "different challenges")
        for key, job in jobs.items():
            if variant == "release":
                path, = (folder/"replayed"/key).glob("*.log")
                digest = sha256(path.read_bytes()).hexdigest()
                require(logs.setdefault(key, digest) == digest, "changed release log")
                job = dict(job, release_sha256=digest, release_result="pass")
            session(folder, job, variant, counts[key], inputs[key], runners=runners)
        versions[name] = runners
    return dict(runners=versions, release=logs)


def summary(report):
    jobs = ledger()
    require(set(report) == {"runners", "release"} and set(report["runners"]) == set(NAMES)
            and set(report["release"]) == jobs.keys(), "different matrix")
    hashes = [h for name in NAMES for h in report["runners"][name]]
    require(all(len(pair) == 2 for pair in report["runners"].values()) and len(set(hashes)) == 8,
            "wrong runner set")
    for h in [*hashes, *report["release"].values()]:
        require(len(h) == 64 and bytes.fromhex(h).hex() == h, "bad digest")
    diffs = Counter()
    for key, job in jobs.items():
        boot = "warm" if key.startswith("obs-") else "cold"
        mode = key.rsplit("-", 1)[1]
        if report["release"][key] != job["original_sha256"]:
            diffs[boot+"-"+mode] += 1
    return dict(release_jobs=len(jobs), original_timing_vs_release=dict(diffs),
                overlap=Counter(r["framed_result"] for r in jobs.values()),
                wait=Counter(r["drain_result"] for r in jobs.values()))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path, help="private directory holding four matrix folders")
    args = cli.parse_args()
    report = build(args.build) if args.build else json.loads(ARCHIVE.read_bytes())
    score = summary(report)
    print(json.dumps(report if args.build else score, indent=2, sort_keys=True))
