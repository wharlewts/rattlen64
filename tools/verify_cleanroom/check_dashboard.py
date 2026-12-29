"""Check a published proof dashboard for drift. This does not run the prover."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_proofs import CRATES, MUTANTS
from proof_jobs import ROOT, write_inventory
from replay_core import AXIOMS, STEP_LIMIT, LIBS, PHASES


def validate_modules(replay):
    names = list(LIBS) + ["rattlen64_" + name for name in CRATES]
    expected = {f"{name}.{phase}.cache" for name in names for phase in PHASES}
    expected.update(("checked_logic", "checked_linux_logic"))
    modules = replay.get("modules")
    if not isinstance(modules, dict) or modules.keys() != expected:
        raise ValueError("incomplete independent kernel inventory")
    if any(type(n) is not int or n <= 0 for n in modules.values()) or sum(modules.values()) != replay["checked"]:
        raise ValueError("invalid independent kernel count")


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


def check(root, report, csv_path):
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        inventory = write_inventory(root, out)
        validate(report, inventory)
        validate_modules(report["replay"])
        if (out/"functions.csv").read_bytes() != csv_path.read_bytes():
            raise ValueError("function inventory differs from the current source")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("inventory", type=Path)
    args = parser.parse_args()
    check(ROOT, json.loads(args.report.read_text()), args.inventory)
    print("Dashboard agrees with the current source and audit policy.")
