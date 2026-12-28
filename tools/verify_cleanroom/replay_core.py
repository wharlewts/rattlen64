"""Rebuild Rattle from the installed proof kit and replay console proofs with antt-core.

The regular audit checks the two bundled logic directories. This longer check
rebuilds the library caches and includes every console crate's own theorem,
contracts and typing caches. Never read a previous build's target directory.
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
import time

from audit_proofs import CRATES, console_crates

ROOT = Path(__file__).resolve().parents[2]
AXIOMS = ("Prim.Axiom.ac", "Prim.Axiom.lem")
LIBS = ("core", "global", "alloc", "os", "access", "heap", "std")
PHASES = ("contracts", "theorem", "typing")
# The preview kit's heap proof can exceed the independent checker's
# default of 50 million steps per task. Limit exhaustion is a failure.
STEP_LIMIT = 500_000_000


def tree_digest(crates):
    digest = hashlib.sha256()
    for crate in sorted(console_crates(crates)):
        for p in sorted((crates / crate).rglob("*")):
            if not p.is_file() or "target" in p.relative_to(crates).parts:
                continue
            digest.update(p.relative_to(crates).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(p.read_bytes()).digest())
    return digest.hexdigest()


def inputs(crates):
    """Use the n64 dependency closure, plus the independent history crate."""
    proof = crates / "n64/target/prove"
    roots = list((proof / "recheck/bazel-out").glob("*/bin"))
    if len(roots) != 1:
        raise ValueError("expected one fresh standard library build")
    root = roots[0]
    paths = [root / "bazel" / name for name in ("checked_logic", "checked_linux_logic")]
    for phase in PHASES:
        for lib in LIBS:
            paths.append(root / "library" / lib / f"{lib}.{phase}.cache")
    packages = {}
    for owner in ("n64", "history"):
        for folder in (crates / owner / "target/prove/crates").glob("rattlen64_*"):
            name = folder.name.removeprefix("rattlen64_")
            if name in packages:
                raise ValueError(f"duplicate proof tree for {name}")
            packages[name] = folder
    if set(packages) != set(CRATES):
        raise ValueError(f"proof inventory mismatch {sorted(set(packages) ^ set(CRATES))}")
    for name in CRATES:
        folder = packages[name]
        for phase in PHASES:
            path = folder / f"{folder.name}.{phase}.cache"
            if phase == "theorem" and not (path / f"Rattle-{folder.name}-crate-src.oantt").is_file():
                raise ValueError(f"missing crate source theorem for {name}")
            paths.append(path)
    for path in paths:
        if not any(path.glob("*.oantt")):
            raise ValueError(f"empty proof input {path}")
    return paths


def verify_output(log, paths, file_counts):
    """Require explicit evidence that both kernels visited every input."""
    if not log.rstrip().endswith("\npassed"):
        raise ValueError("missing kernel success marker")
    seen = {}
    kernel = None
    for line in log.splitlines():
        if line.startswith("kernel: "):
            kernel = line.split()[-1]
            if kernel in seen:
                raise ValueError("duplicate kernel report")
            seen[kernel] = {}
        match = re.match(r'^"(.+)": (\d+) modules? checked; not checked: (\d+) files? with statements alone, '
                         r'(\d+) second files? with the same items; not read:', line)
        if match:
            name, count, skipped, duplicates = match.groups()
            if kernel is None or name in seen[kernel] or int(skipped):
                raise ValueError(f"unexpected or incomplete kernel result for {name}")
            # AnTT coalesces identical items across roots. Include duplicates
            # for file accounting, but never count them as additional proofs.
            if int(count) + int(duplicates) != file_counts.get(name):
                raise ValueError(f"kernel file inventory mismatch for {name}")
            seen[kernel][name] = int(count)
    if set(seen) != {"new", "proved"} or seen["new"] != seen["proved"]:
        raise ValueError("kernel inventories disagree")
    modules = seen["proved"]
    if set(modules) != set(map(str, paths)):
        raise ValueError("kernel input coverage mismatch")
    for path, count in modules.items():
        if not count:
            raise ValueError(f"no modules checked in {path}")
    return {Path(p).name: n for p, n in modules.items()}


def replay(crates, logdir, jobs):
    paths = inputs(crates)
    file_counts = {str(p): sum(f.is_file() for f in p.glob("*.oantt")) for p in paths}
    inventory = {p.name: file_counts[str(p)] for p in paths}
    if len(inventory) != len(paths):
        raise ValueError("ambiguous kernel input directory names")
    (logdir / "input_counts.json").write_text(json.dumps(inventory, indent=2) + "\n")
    cmd = ["antt-core", "--kernel", "both", "-j", str(jobs), "--step-limit", str(STEP_LIMIT),
           "--allow-native-ext", "char,nat,string", "--allow-axioms", ",".join(AXIOMS), *paths]
    logfile = logdir / "kernels.log"
    with logfile.open("wb") as f:
        subprocess.run(cmd, check=True, stdout=f, stderr=subprocess.STDOUT)
    return verify_output(logfile.read_text(), paths, file_counts)


def build(crates, logdir, jobs):
    for name in ("history", "n64"):
        cmd = ["cargo-rattle", "prove", "--no-cache", "-j", str(jobs)]
        if name == "n64":
            cmd.append("--recheck")
        env = os.environ.copy()
        env.pop("CARGO_TARGET_DIR", None)
        env["ANTT_CACHE_DIR"] = str(crates.parent / f"cache-{name}")
        print(f"Rebuilding {name} in an isolated directory", flush=True)
        with (logdir / f"{name}.log").open("wb") as f:
            subprocess.run(cmd, check=True, cwd=crates / name, env=env, stdout=f, stderr=subprocess.STDOUT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New evidence directory")
    parser.add_argument("-j", "--jobs", type=int, default=8)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("jobs must be positive")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="rattle-core-") as work:
        crates = Path(work) / "crates"
        source = ROOT / "crates"
        for name in console_crates(source):
            shutil.copytree(source / name, crates / name, ignore=shutil.ignore_patterns("target"))
        digest = tree_digest(crates)
        build(crates, out, args.jobs)
        print("Checking console, logic and library modules with both kernels", flush=True)
        modules = replay(crates, out, args.jobs)
    report = dict(crates_sha256=digest, crates=CRATES, allowed_axioms=AXIOMS,
                  allowed_native=["char", "nat", "string"], kernels=["new", "proved"],
                  step_limit=STEP_LIMIT, modules=modules, checked=sum(modules.values()),
                  elapsed_seconds=round(time.monotonic() - start, 2))
    (out / "replay.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Verified {report['checked']} modules including {len(CRATES)} console crates")


if __name__ == "__main__":
    main()
