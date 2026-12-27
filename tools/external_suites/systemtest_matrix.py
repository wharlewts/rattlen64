"""Build or check pinned n64-systemtest images without distributing any ROMs.

Use a trusted local checkout of the matching upstream revision for offline
builds. All source edits happen in disposable copies. The historical group
intentionally retains the standalone COP0 suite's leaked timer interrupt.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from run_external_suites import systemtest_counts

SOURCE = "f53165dafa82e8fccf516527f797e8a7a9e4988d"
# Features, per-image step limit, category totals, SHA-256.
IMAGES = {
    "all": ("base,timing,cycle,cop0hazard", 2_000_000_000,
            {"Base": 4746, "Timing": 1630, "Cycle": 9, "CP0-hazards": 5},
            "8536e9b93e62408fe88e377407610e6e93c9f9c11bd7f0e172d50d191a4d3072"),
    "fulltiming": ("timing", 1_000_000_000, {"Timing": 1630},
                   "9369078195ec0ae5125054a982bbe93e237d5206dbcbe2a29751b19bc1ada4c8"),
    "timing_no_cmp2": ("timing", 1_000_000_000, {"Timing": 1623},
                       "9aae0df021593e88f64c5e0a8377bdf2c6e0e7a9c157a2626ee8c1f0077ffa5e"),
    "cycle_only": ("cycle", 200_000_000, {"Cycle": 9},
                   "5f6ed5342daee31832ec9a65ad0277c58ff2c96129655509a1b868522c561f40"),
    "cop0hazard_only": ("cop0hazard", 200_000_000, {"CP0-hazards": 5},
                        "9298a22dd6ac0a24d3bfa01197a8ad1c0cf4d9af94d0d31b41a9671a83525ad0"),
    "restore-compare": ("cop0hazard", 200_000_000, {"CP0-hazards": 5},
                        "9e24c99e30368f19b7e55116cbc2ac468a1e5ece8ef2f3c2ebbff3fba77d3b97"),
    "base,cop0hazard": ("base,cop0hazard", 500_000_000, {"Base": 4746, "CP0-hazards": 5},
                        "51e222854a675417c6aa8af49f78f277dfe3de175c8bcaa23200c694069cdb77"),
}
GROUPS = {
    "combined": ("all",),
    "historical": ("cycle_only", "cop0hazard_only", "timing_no_cmp2"),
    "controls": ("fulltiming", "restore-compare", "base,cop0hazard"),
    "everything": tuple(IMAGES),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_source(tree, name):
    """Reproduce only the two explicitly labelled diagnostic variants."""
    if name == "restore-compare":
        path = tree / "src/tests/cop0/mod.rs"
        expected = "0e30ad6caf4ed73984cc1b0f323c5c12d0cfe6dca1e2327150667a5fc2a3c1c5"
        before = "                set_count(backup_count);"
        # CountHazards crosses zero. Restore the unchanged Compare register
        # to acknowledge IP7 before tests that assert the complete Cause.
        after = before + "\n                crate::cop0::set_compare(crate::cop0::compare());"
    elif name == "timing_no_cmp2":
        path = tree / "src/tests/testlist.rs"
        expected = "c2f1405e390979d6eb189110b7b98d65ebfdffa7ac66adb722657c30ecff21d2"
        before = "Box::new(super::cop0::compare::CompareInterruptSignalling2 {}),"
        after = "// FILTERED by nemu64_levels.py: " + before
    else:
        return
    text = path.read_text()
    if digest(path) != expected or text.count(before) != 1:
        raise ValueError(f"{name} requires the unmodified {SOURCE} source tree")
    path.write_text(text.replace(before, after))


def build(source, dest, names):
    if dest == source or source in dest.parents:
        raise ValueError("keep built images outside the source tree")
    dest.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "target"
        for name in names:
            tree = Path(tmp) / name
            shutil.copytree(source, tree, ignore=shutil.ignore_patterns(".git", "target"))
            prepare_source(tree, name)
            features, _, _, expected = IMAGES[name]
            cmd = ["cargo", "run", "--offline", "--locked", "--release",
                   "--no-default-features", "--features", features]
            image = target / "mips-nintendo64-none/release/n64-systemtest.z64"
            image.unlink(missing_ok=True)
            print(f"Building {name}", flush=True)
            with (dest / f"{name}.build.log").open("wb") as log:
                subprocess.run(cmd, cwd=tree, check=True, stdout=log, stderr=subprocess.STDOUT,
                               env=dict(os.environ, CARGO_TARGET_DIR=str(target)))
            if digest(image) != expected:
                raise ValueError(f"unexpected image for {name}, got {digest(image)}")
            shutil.copyfile(image, dest / f"{name}.z64")


def outcome(name, log):
    _, limit, totals, _ = IMAGES[name]
    counts = systemtest_counts(log)
    done = re.findall(r"^NEMU64_DONE reason=emux_exit steps=(\d+) ", log, re.M)
    failures = re.findall(r"^Test .+? failed(?: with exception)?:.*$", log, re.M)
    if (not log.startswith("RATTLEN64_PIPELINE enabled\n") or "NEMU64_ERROR" in log
            or len(done) != 1 or not 0 < int(done[0]) <= limit
            or {c: row["total"] for c, row in counts.items()} != totals
            or sum(row["failed"] for row in counts.values()) != len(failures)):
        raise ValueError(f"invalid, incomplete or inconsistent run for {name}")
    return dict(status="FAIL" if failures else "PASS", counts=counts,
                steps=int(done[0]), failed_lines=len(failures))


def run(runner, roms, out, names):
    out.mkdir(parents=True, exist_ok=False)
    summary = dict(source=SOURCE, runner_sha256=digest(runner), pipeline=True, domain="I_boot",
                   reset="cold IPL3", memory_bytes=8 << 20, controllers="none",
                   timing="UNPINNED", results={})
    for name in names:
        _, limit, _, expected = IMAGES[name]
        path = roms / f"{name}.z64"
        if digest(path) != expected:
            raise ValueError(f"unexpected ROM hash for {path}")
        item = dict(rom_sha256=expected, max_steps=limit, status="INCOMPLETE")
        summary["results"][name] = item
        report = out / "summary.json"
        report.write_text(json.dumps(summary, indent=2) + "\n")
        log = out / f"{name}.log"
        with log.open("wb") as stream:
            subprocess.run([runner, path, str(limit), "--pipeline"], check=True,
                           stdout=stream, stderr=subprocess.STDOUT, timeout=900)
        item.update(outcome(name, log.read_text()))
        report.write_text(json.dumps(summary, indent=2) + "\n")
        print(name, item["status"], item["counts"], flush=True)
    return all(item["status"] == "PASS" for item in summary["results"].values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", choices=GROUPS, default="combined")
    parser.add_argument("--roms", required=True, type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--build-from", type=Path, help="Local source tree containing Cargo.toml")
    action.add_argument("--runner", type=Path, help="Built nemu64_runner executable")
    parser.add_argument("--out", type=Path, help="New directory for raw logs and summary")
    args = parser.parse_args()
    names = GROUPS[args.group]
    if args.build_from:
        build(args.build_from.resolve(), args.roms.resolve(), names)
    elif not args.out:
        parser.error("running requires --out")
    elif not run(args.runner.resolve(), args.roms.resolve(), args.out, names):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
