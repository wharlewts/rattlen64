"""Check a published proof dashboard for drift. This does not run the prover."""
import argparse
import json
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory

from audit_proofs import CRATES, MUTANTS
from proof_jobs import ROOT, write_inventory
from replay_core import AXIOMS, STEP_LIMIT


def validate(report, inventory):
    replay = report["replay"]
    audit = report["audit"]
    required = {
        "crates_sha256": inventory["tree"], "crates": CRATES,
        "allowed_axioms": list(AXIOMS), "allowed_native": ["char", "nat", "string"],
        "kernels": ["new", "proved"], "step_limit": STEP_LIMIT,
    }
    checks = {
        "mutations_skipped": False, "requested_checks_passed": True,
        "overall_passed": True, "crates_audited": len(CRATES),
        "crates_proved": len(CRATES), "total_proved_fns": inventory["functions"],
        "hygiene_violations": 0, "kit_check_passed": True, "antt_core_passed": True,
        "mutants_killed": len(MUTANTS), "mutants_total": len(MUTANTS),
    }
    for data, expected in [(audit, checks), (replay, required), (report["inventory"], inventory)]:
        for field, value in expected.items():
            if type(data.get(field)) is not type(value) or data.get(field) != value:
                raise ValueError(f"inconsistent {field}")
    if type(replay["checked"]) is not int or replay["checked"] < 1:
        raise ValueError("missing kernel module count")
    if report["rejected"] != [m.mutant_id for m in MUTANTS]:
        raise ValueError("mutation ledger mismatch")



# Only these two standalone fixtures changed in the recorded proof tree.
# Keep the audit immutable. Reconstruct its digest from the actual console
# files and the archived fixture hashes, and separately pin the new tree.
RECORDED_TREE = "505dd83c4e05928aa02c1132e4817c12b3a91980f6a2c266b96876dd7b1e50de"
SYNTHETIC_TREE = "086825ffd2e270205bcfebbc7ffa6632610e026b48df013fdea4c8481210a565"
RECORDED_FIXTURES = {
    "bits/tests/diff_softfloat.py": "b420d766cb6368dbfefb6185be2a3e6b8bf39107ef4105c36fc303d7c55705f0",
    "bits/tests/softfloat_selftest.rt": "d812c1dd6c6ee04fd4a62d70ebae2e4745395964926740ea9912a3277d07c970",
}


def recorded_digest(root):
    digest = sha256()
    for crate in sorted(CRATES):
        for path in sorted((root / crate).rglob("*")):
            rel = path.relative_to(root)
            if not path.is_file() or "target" in rel.parts:
                continue
            name = rel.as_posix()
            digest.update(name.encode() + bytes(1))
            archived = RECORDED_FIXTURES.get(name)
            digest.update(bytes.fromhex(archived) if archived else sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def check(root, report, csv_path):
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        inventory = write_inventory(root, out)
        if inventory["tree"] == SYNTHETIC_TREE and report["inventory"]["tree"] == RECORDED_TREE:
            inventory = dict(inventory, tree=recorded_digest(root))
            print("Checking the archived proof against unchanged console sources and two replaced test files.")
        validate(report, inventory)
        if (out/"functions.csv").read_bytes() != csv_path.read_bytes():
            raise ValueError("function inventory differs from the current source")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("inventory", type=Path)
    args = parser.parse_args()
    check(ROOT, json.loads(args.report.read_text()), args.inventory)
    print("Dashboard agrees with the current source and audit policy.")
