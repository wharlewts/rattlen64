"""Reduce the independent kernel reports and compare every matched release log."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from prove_repeat_lw import HERE, ROOT, sources
from check_dashboard import validate, validate_modules
from proof_jobs import write_inventory

sys.path.insert(0, str(ROOT/"tools/timing_candidate"))
from rdp_replay import ARCHIVE, inventory, ledger, require, session

REPORT = HERE/"repeat-certificate.json"


def matrix(folder):
    jobs = ledger()
    hashes = (folder/"hashes").read_bytes()
    runners = [line.split()[0] for line in hashes.decode().splitlines()]
    counts, inputs = inventory(folder, jobs, sha256(hashes).hexdigest())
    reference = json.loads(ARCHIVE.read_bytes())["release"]
    for key, job in jobs.items():
        expected = dict(job, release_sha256=reference[key], release_result="pass")
        session(folder, expected, "release", counts[key], inputs[key], runners=runners)
    return dict(runners=runners, logs=len(jobs), records=sum(counts.values()),
                release=sha256(ARCHIVE.read_bytes()).hexdigest())


def certificate(proofs, jobs, declarations):
    audit = json.loads((proofs/"audit.json").read_bytes())
    replay = json.loads((proofs/"verify/replay.json").read_bytes())
    rejected = [item["mutant_id"] for item in audit["mutations"]["ledger"]]
    return dict(audit=audit["summary"], replay=replay, rejected=rejected,
                inventory=declarations, matched=matrix(jobs))


def check(report, declarations):
    validate(report, declarations)
    validate_modules(report["replay"])
    matched = report["matched"]
    require(matched["logs"] == len(ledger()) and matched["records"] == 31408 and
            matched["release"] == sha256(ARCHIVE.read_bytes()).hexdigest(), "bad reference")
    require(len(set(matched["runners"])) == len(matched["runners"]) == 2 and
            all(len(h) == 64 and bytes.fromhex(h).hex() == h for h in matched["runners"]),
            "invalid runner hashes")


def run(build=None):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        _, tree = sources(work)
        declarations = write_inventory(tree, work)
        report = certificate(*build, declarations) if build else json.loads(REPORT.read_bytes())
        check(report, declarations)
    return report


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--build", nargs=2, type=Path, metavar=("PROOFS", "MATRIX"))
    args = parser.parse_args()
    result = run(args.build)
    print(json.dumps(result if args.build else result["inventory"], indent=2))
